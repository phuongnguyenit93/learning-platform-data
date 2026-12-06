# Vary and the Risk of Returning the Wrong Representation Across Requests

Two users both request `GET /catalog`. The first sends `Accept-Language: vi` and wants Vietnamese content; the second sends `Accept-Language: en` and wants English. Same URL, same method, and both responses may be `200 OK` — **yet the selected representation must differ**.

An origin may return:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language
Content-Language: vi
ETag: "catalog-vi-v2"
Content-Type: application/json

{"title":"Catalog","version":2}
```

The `Vary: Accept-Language` header informs an HTTP cache that **it cannot look solely at the URL to select a stored response for subsequent requests**. Before reusing it, the cache must compare the incoming request's `Accept-Language` header against the request that produced the stored response, following HTTP matching rules. If a CDN caches the Vietnamese version and serves it to an English requester merely because `/catalog` matches, that is a **variant mismatch error**.

The severity escalates sharply when variants depend on `Origin`, cookies, login sessions, or tenants: picking the wrong entry can not only display the wrong language, but also **leak another user's data or emit wrong CORS metadata**. `Vary` is a **representation-selection mechanism in HTTP caching**, never an authentication or authorization mechanism.

This lesson belongs to the **Caching** chapter under `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The module explores the complete HTTP request–response journey through URL, method, status code, headers, body, protocol versions, and connections; practicing message reading, cache analysis, redirects, content negotiation, and transport errors so client and server communicate semantically. The direct topic here is **"Vary and the Risk of Returning the Wrong Representation Across Requests"**.

## 1. Learning Objectives and the Real Problem to Solve

After this lesson, you will be able to:

1. Explain `Vary` as a **response header** describing request fields that influence representation selection.
2. Distinguish the **primary cache key** (typically method + target URI) from **secondary matching** driven by `Vary`.
3. Predict when a cached response can be reused when request headers **match, differ, or are absent**.
4. Explain `Vary: *`, how caches handle multiple field names, case-insensitive header names, and permissible normalizations.
5. Choose `Vary` appropriately for `Accept-Language`, `Accept-Encoding`, `Origin`, and other content negotiation dimensions.
6. Recognize risks of **wrong-language**, **wrong-encoding**, **CORS metadata mix-ups**, and **cross-user/tenant cache leaks**.
7. Understand why `Vary: Cookie` or `Vary: Authorization` is **not a security substitute for `private`/`no-store` and authorization**.
8. Apply `Cache-Control`, `ETag`/`If-None-Match`/`304`, status/method, redirects, and cache age accurately to the selected variant.
9. Read `curl`, Browser DevTools, `Cache-Status`, and origin/edge logs to diagnose Vary mismatches.
10. Practice Java `HttpServer`/`HttpClient` with four language × encoding variants and an `Origin`-based CORS response.

### 1.1. Three Independent HTTP Cache Questions

| Question | Example | Does `Vary` Solve It? |
| --- | --- | --- |
| **May the response be stored?** | `no-store`, `private`, `Authorization`, method/status | **No**; that is *storage eligibility* |
| **Which stored response fits the new request?** | Same URI yet different `Accept-Language` | **Yes**; secondary matching |
| **May the chosen stored response be reused now?** | `Age`, `max-age`, `no-cache`, `must-revalidate` | **Not directly**; that is *freshness/reuse* |
| **Is the caller allowed to view this content?** | User A vs. B, tenant and token | **No**; that is authentication/authorization |

**A "fresh" cached response that fails `Vary` matching still must not be served to another request.** Likewise, matching `Vary` does not turn a `no-store` response into storable, does not turn user B into user A, and never skips permission checks.

### 1.2. Visual Overview

```mermaid
flowchart TD
    A["GET /catalog, Accept-Language: vi"] --> O["Origin: selects vi representation"]
    O --> R["200 vi body, Vary: Accept-Language"]
    R --> C["Cache may store entry"]
    B["GET /catalog, Accept-Language: en"] --> K{"Stored entry matches URI/method?"}
    C --> K
    K -- "No" --> F["MISS/forward upstream"]
    K -- "Yes" --> V{"Do Vary fields match new request?"}
    V -- "No: vi vs en" --> F
    V -- "Yes" --> T{"Do freshness and policies allow reuse?"}
    T -- "Yes" --> H["May return stored body"]
    T -- "No" --> Q["Revalidate/fetch or error per rules"]
```

A cache can hold **multiple variants** under the same primary key. One variant failing to match **does not mean the resource is uncacheable**; the cache can select another variant or forward the request to fetch the needed representation.

## 2. Representations, Negotiation, and the Role of `Vary`

### 2.1. "Same Resource" Does Not Mean "Same Bytes"

One resource `/docs/start` can be represented as:

- Vietnamese HTML when `Accept-Language: vi`.
- English HTML when `Accept-Language: en`.
- JSON when `Accept: application/json` (if supported by the server).
- Gzip HTML when `Accept-Encoding: gzip`.
- Brotli HTML when `Accept-Encoding: br`.
- Response with a specific `Access-Control-Allow-Origin` depending on `Origin`.

A **representation** is the selected content/metadata of a resource for an HTTP exchange. `Content-Type`, `Content-Language`, and `Content-Encoding` describe the **selected representation**; `Vary` tells caches **which request header fields participated in that selection**.

### 2.2. `Vary` Is a Response Field, Not a Request Cache Directive

```http
GET /docs/start HTTP/1.1
Host: docs.example.test
Accept-Language: vi

HTTP/1.1 200 OK
Vary: Accept-Language
Content-Language: vi
Cache-Control: public, max-age=120
```

- **Request** carries `Accept-Language`, hinting the client's capability/preference.
- **Origin response** carries `Vary`, describing the negotiation dimension.
- **HTTP cache** uses `Vary` field names to check whether a subsequent request matches the request tied to a stored response.
- **Client** still needs to interpret `Content-Language`/body appropriately; `Vary` does not force the origin to support every requested language.

If a request injects `Vary: Accept-Language` itself, **that is not an authoritative response policy**. The response generator must emit `Vary` matching its actual selection logic.

### 2.3. `Vary` Contains Field Names, Not Variant Values

```http
Vary: Accept-Language, Accept-Encoding
```

This header contains **request field names**, never:

```text
Vary: vi, gzip     # WRONG: not header field names
```

Values such as `vi`/`gzip` reside on the **request that generated the stored response** and are compared by the cache against new requests. `Vary` merely lists which request headers to compare.

### 2.4. Do Not Confuse `Vary` with `Content-Language`

```http
Content-Language: vi
Vary: Accept-Language
```

`Content-Language: vi` describes the language of the selected representation; `Vary: Accept-Language` names the request field that creates the variance.

An origin might return English by default when a request omits `Accept-Language`; treat that as **a distinct variant for requests missing the header**. Do not assume "header omitted" and "header sends `en`" automatically match merely because both currently produce an English body.

### 2.5. When Is `Vary` Unnecessary?

If the origin returns **the exact same selected representation and cache-significant headers** for every value of a request header, there is no reason to list that header purely for decoration. For instance, a `/health` endpoint returning static JSON without content negotiation should not add `Vary: User-Agent` just because `User-Agent` arrived.

Conversely, if a resource genuinely changes representation by `Accept-Encoding` yet omits `Vary: Accept-Encoding`, a cache may serve gzip bytes to a client that cannot decode gzip. **Emitting `Vary` accurately reflects actual selection logic.**

## 3. Primary Key and Secondary Matching: How Caches Pick Entries

### 3.1. Primary Key First, `Vary` Second

HTTP caching defines the primary cache key typically using **method and target URI**. In many implementations, GET is the common case, and the key incorporates scheme/authority/path/query as a complete URI. Never collapse the key to pathname alone while dropping query/scheme/host.

Example:

```text
GET https://api.example.test/catalog?page=1
GET https://api.example.test/catalog?page=2
GET https://other.example.test/catalog?page=1
```

These are distinct target URIs. `Vary` **never replaces** the primary key and **never causes query strings to be ignored**.

A cache may apply custom keys/partitioning where permitted, yet must ensure requests expecting different representations or security contexts are never conflated.

### 3.2. Secondary Matching Against the Request That Produced the Stored Response

Suppose the cache holds:

```text
Primary key:
  GET https://api.example.test/catalog

Stored request fields:
  Accept-Language: vi
  Accept-Encoding: gzip

Stored response:
  Vary: Accept-Language, Accept-Encoding
  ETag: "catalog-vi-gzip-v2"
  Content-Language: vi
  Content-Encoding: gzip
```

New request:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept-Language: vi
Accept-Encoding: gzip
```

A **Vary match** can succeed if the cache applies proper HTTP field comparison rules and other checks pass. If the new request changes to `Accept-Language: en`, `Vary` fails to match and the stored `vi` body must not be reused.

### 3.3. One URI Can Hold Multiple Stored Variants

| Variant | Stored Request `Accept-Language` | Stored Request `Accept-Encoding` | Body Metadata |
| --- | --- | --- | --- |
| A | `vi` | `gzip` | Vietnamese, gzip |
| B | `vi` | absent | Vietnamese, identity |
| C | `en` | `gzip` | English, gzip |
| D | `en` | absent | English, identity |

Two request fields with two options each produce up to four combinations here. Across dozens of languages, encodings, A/B buckets, and other header values, variant count can explode.

**"One URI" does not mean "one cached response."** Conversely, caches are not obligated to store every variant; caches may decline storage or evict entries per policy and resource limits.

### 3.4. Freshness Comes After Variant Matching

Suppose the cache holds a **fresh variant A** and a **stale variant C**. An `en+gzip` request must choose **variant C** or fetch/revalidate appropriately; it must never serve A merely because A is fresh.

```text
Request: GET /catalog, Accept-Language: en, Accept-Encoding: gzip

A: vi + gzip, fresh  -> DOES NOT match Vary
C: en + gzip, stale  -> matches, but must undergo validation/stale rules
```

`Date`, `Age`, `Expires`, and `Cache-Control` only decide **whether the selected variant can be used**; they never turn variant A into C.

### 3.5. Cache Keys and Fingerprinting Are No Small Matter

A custom CDN key such as:

```text
cacheKey = pathOnly
```

strips scheme, host, query parameters, and any variation, risking wrong representations. Another key:

```text
cacheKey = URI + raw Authorization token + all Cookie headers
```

can cause **cardinality explosion**, leak secrets into logs/metadata, and still **fails to replace authorization**. Neither pattern is recommended. Key design must rely on the representation contract, trusted identity partitioning, and HTTP rules.

## 4. `Vary` Matching Rules: Commonly Overlooked Details

### 4.1. Every Request Field Listed in `Vary` Must Match

Response:

```http
Vary: Accept-Language, Accept-Encoding
```

For a stored response to match a new request, both dimensions must satisfy HTTP field-matching rules. You cannot match language alone while ignoring encoding. Nor can you pick a variant by matching ETag while skipping `Vary`, because ETag does not replace variant selection.

| Stored Request | New Request | Can Match? | Explanation |
| --- | --- | --- | --- |
| `vi` / `gzip` | `vi` / `gzip` | Yes | Both dimensions match, assuming other conditions hold |
| `vi` / `gzip` | `en` / `gzip` | No | Language differs |
| `vi` / `gzip` | `vi` / absent encoding | No under normal comparison | Presence/value of `Accept-Encoding` differs |
| absent language / `gzip` | absent language / `gzip` | Yes | Both omit language field |
| absent language / `gzip` | `en` / `gzip` | Not by default | Absent does not automatically equal `en` |
| `vi` / absent encoding | `vi` / `gzip;q=0` | Not by default | Missing header differs from present header |

This table uses simple requests without specialized normalizations. In production, matching may apply **HTTP-permitted normalizations** before comparing; never normalize arbitrarily by guesswork.

### 4.2. Header Field Names Are Case-Insensitive

```http
Vary: accept-language, ACCEPT-ENCODING
```

HTTP field names are case-insensitive. Hence `accept-language` and `Accept-Language` refer to the exact same request field. Never create two distinct dimensions merely due to letter casing. HTTP/2 and HTTP/3 lowercase field names on the wire, while `Vary` semantics remain identical.

### 4.3. Missing Headers: A Distinct Case

Suppose a stored response was produced by:

```http
GET /catalog HTTP/1.1
Host: api.example.test
```

with no `Accept-Language`, and the origin returned default English with `Vary: Accept-Language`. A new request sends:

```http
Accept-Language: en
```

**Do not assume the two requests match as variants** merely because the origin happens to pick English for both. Presence/absence matching and semantic normalization must follow HTTP rules. Absence in both requests can match; present on one side and absent on the other normally does not match.

### 4.4. Header Values May Be Normalized, Within Limits

HTTP caching allows certain transformations when checking `Vary` matches, such as:

- Adding/removing optional whitespace where semantics remain unchanged.
- Combining multiple header field lines of the same name per that field's rules.
- Normalizations allowed by the **field's definition** and understood by the cache, such as normalizing list values with well-defined semantics.

**Never assume all header values are case-insensitive or that list elements can be reordered freely.** `Accept-Language` carries quality weights; `Accept-Encoding` carries preference/coding semantics; `Origin` carries scheme/host/port; `Cookie` carries session context. When a cache cannot prove two forms are equivalent, the safe choice is non-match and fetching/validating the proper variant.

### 4.5. Multiple `Vary` Lines and Field Name Ordering

A response might emit:

```http
Vary: Accept-Language
Vary: Accept-Encoding
```

or combined form:

```http
Vary: Accept-Language, Accept-Encoding
```

Semantically both list the same two request fields; caches must apply HTTP field-list semantics. Listing order is not a priority rule ("check language first, skip encoding second").

### 4.6. `Vary: *` Has Special Meaning

```http
HTTP/1.1 200 OK
Vary: *
Cache-Control: public, max-age=300
```

`*` means the origin cannot or declines to describe selection dimensions via a list of header fields. Under HTTP caching rules, **`Vary` matching always fails** for `Vary: *`: a cache cannot reuse that stored response to satisfy another request in the normal way.

**Distinguish carefully:**

- `Vary: *` **is not strictly equivalent to `Cache-Control: no-store`**. It blocks reuse because selection matching cannot succeed, rather than issuing a storage prohibition like `no-store`.
- `max-age=300` does not make `Vary: *` matchable.
- Never use `Vary: *` as a substitute for authorization, `no-store`, or purging.
- Emitting `Vary: *` indiscriminately degrades HTTP cache reuse.

### 4.7. `Vary` Can Change Between Deployments

Suppose the origin used to return:

```http
Vary: Accept-Language
```

and after deployment returns:

```http
Vary: Accept-Language, Accept-Encoding
```

Cached entries carrying the older metadata can still be served within their constraints until updated, stale, purged, or replaced by validation/a new response. **Updating origin response headers does not automatically update fresh stored entries in browsers/CDNs.**

When changing negotiation logic, plan versioning/invalidation, cache rules, and rollout testing across existing variants.

### 4.8. `Vary` Need Not List Every Request Header

Example:

```http
GET /catalog HTTP/1.1
Host: api.example.test
User-Agent: ExampleClient/1.0
Accept-Language: vi
Accept-Encoding: gzip
X-Request-Id: demo-123
```

If the origin changes representation solely by language and encoding, the appropriate `Vary` is:

```http
Vary: Accept-Language, Accept-Encoding
```

Do not add `User-Agent` or `X-Request-Id` simply because they are present. `Vary` should reflect **fields that actually affect selection**; adding extra dimensions lowers hits and bloats storage/metadata.

## 5. `Accept-Language`: One Wrong Variant Means Wrong Content

### 5.1. Language Content Negotiation

Two requests:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: vi
```

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: en
```

Origin:

```http
HTTP/1.1 200 OK
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=120
Content-Type: text/html; charset=utf-8

<h1>Guide</h1>
```

A corresponding English response has `Content-Language: en` and an English body. If a CDN keys solely by URL, an English client can receive the Vietnamese page (or vice versa). That is a variant bug even though both are public content.

### 5.2. Quality Values: Never Do Naive Substring Checks

A real request might look like:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.6
```

This header conveys preference weights, not just a short token. A production server needs proper syntax/selection semantics, fallbacks, and locale policy. Never use `header.contains("vi")` as a real parser: it breaks on unrelated values, whitespace, q-values, and regional subtags.

In the Java lab later, to make cache matching easy to observe, **we deliberately match only the exact values `vi` and `en`** and state the parser's limitation openly. Never claim such demo logic represents full HTTP language negotiation support.

### 5.3. Default Language When the Header Is Omitted

```http
GET /help HTTP/1.1
Host: docs.example.test
```

The origin may pick English by default. It still needs `Vary: Accept-Language` in the response if selection depends on `Accept-Language` for other requests. Caches must track **absence** of the field from the original request rather than assuming absent always equals English.

### 5.4. Language in URI vs. Header

Two designs:

```text
/help?lang=vi
/help?lang=en
```

and:

```text
/help
Accept-Language: vi or en
```

With query-based URLs, target URIs already differ so primary cache keys distinguish them. With header-based negotiation, **`Vary`** is typically the essential secondary matching dimension.

Even so, if both URI query **and** request header affect the representation, the origin must enforce a consistent contract and appropriate cache key. Never drop `?lang=vi` from the key thinking `Vary` covers it.

### 5.5. Does User Language Preference via Cookie Differ?

An application might read language from `Cookie: locale=vi` instead of `Accept-Language`. If the response is public-cacheable and selection depends on a Cookie, a CDN needs proper key/partitioning policy; `Vary: Accept-Language` **does not cover cookie logic**.

However, `Vary: Cookie` can spawn massive variant counts and risk session metadata leaks. It is usually more effective to **put language selection into a normalized URL**, separate personal cookies from public representations, or disable shared caching if the body is personalized.

### 5.6. How to Regression-Test Language Variants

| Request | Expected | Defect to Catch |
| --- | --- | --- |
| `Accept-Language: vi` | `Content-Language: vi` and `vi` body | `en` body |
| `Accept-Language: en` | `Content-Language: en` and `en` body | `vi` body |
| Missing `Accept-Language` | Origin contract default | Reusing arbitrary mismatched variant |
| `Accept-Language: vi-VN,...` | Accurate server negotiation | Substring parser mis-selection |
| Alternating `vi`/`en` requests | No cross-mixing of variants | URL-only edge key |
| Revalidating after `vi` ETag change | Revalidates `vi` accurately | Reusing `en` ETag/`304` |
| Every cacheable GET response | Consistent `Vary` | Any code branch missing `Vary` |

## 6. `Accept-Encoding`: Wrong Variant May Be Undecodable

### 6.1. Gzip vs. Identity Representations

Client A:

```http
GET /bundle.js HTTP/1.1
Host: static.example.test
Accept-Encoding: gzip
```

Origin/CDN can return:

```http
HTTP/1.1 200 OK
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=3600
ETag: "bundle-gzip-v12"
Content-Type: application/javascript
```

Client B does not send `Accept-Encoding: gzip`, and wants/receives the identity representation:

```http
HTTP/1.1 200 OK
Vary: Accept-Encoding
Cache-Control: public, max-age=3600
ETag: "bundle-identity-v12"
Content-Type: application/javascript
```

You **must never** serve `gzip` compressed bytes to a client that does not accept that coding simply because the URI matches and the cached entry is fresh.

### 6.2. `Content-Encoding` Differs from `Accept-Encoding`

- `Accept-Encoding`: request header declaring codings the client accepts/prefers.
- `Content-Encoding`: response metadata specifying the coding applied to the selected representation.
- `Vary: Accept-Encoding`: tells caches to compare that negotiation dimension before reuse.

HTTP/2 HPACK and HTTP/3 QPACK compress **headers on the wire**, not `Content-Encoding: gzip` on JSON/HTML bodies. Do not drop `Vary: Accept-Encoding` just because traffic runs over h2/h3.

### 6.3. Identity and Gzip Differ in Bytes and Should Differ in Strong ETags

`gzip` transforms representation bytes. When strong ETags are used for selected coded representations, the origin must manage validators properly: **never casually reuse one strong ETag across two byte-different representations**.

```http
ETag: "bundle-identity-v12"
```

and:

```http
ETag: "bundle-gzip-v12"
```

provide a clean, easy-to-test illustrative design. Weak validators have different semantics, yet byte-range requests still must not mix gzip and identity bytes arbitrarily.

### 6.4. What Does `gzip;q=0` Mean?

```http
Accept-Encoding: gzip;q=0, identity;q=1
```

`gzip;q=0` declares gzip coding **unacceptable**. A server must never run `header.contains("gzip")` and serve gzip bytes; it must parse quality values and negotiate properly. In the Java lab, to avoid misleading assumptions, the demo accepts only exact `Accept-Encoding: gzip`; all other values fall back under a simplified model, **not a full `Accept-Encoding` implementation**.

### 6.5. Compression at a Reverse Proxy Can Alter Required `Vary`

An origin may emit identity JSON while a CDN/reverse proxy compresses to gzip for supporting clients. In that case, the intermediary creates **different coded representations** and must maintain accurate response metadata, cache variants, ETags, and downstream negotiation.

If a CDN omits `Accept-Encoding` from an internal cache key yet performs controlled compression/decompression before responding, that implementation may optimize using its own representation model; **never accuse a CDN of a bug solely because its internal key lacks a raw `gzip` string**—verify final wire bytes, status, metadata, and HTTP semantics.

### 6.6. `Vary` Mismatch and Partial Content

A client requests `Range: bytes=0-999` on a large resource. Cached `206 Partial Content` relies strictly on strong validators and content coding; never stitch partial byte ranges across different encodings or mismatched ETags. Proper `Vary` matching is a prerequisite before reusing stored partial representations.

## 7. `Vary: Origin` and CORS: Wrong Variant Breaks Browser Read Permissions

### 7.1. Dynamic `Access-Control-Allow-Origin`

Suppose a public API allows JavaScript from **two web origins**:

```text
https://app-a.example.test
https://app-b.example.test
```

When requested by A:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Origin: https://app-a.example.test
```

The origin API can reply:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Access-Control-Allow-Origin: https://app-a.example.test
Vary: Origin
Content-Type: application/json

{"category":"public"}
```

When called from a browser on app B, the origin can emit `Access-Control-Allow-Origin: https://app-b.example.test` instead of app A. **The JSON body is identical, yet response metadata varies by request `Origin`**—so caches still need to distinguish variants or guarantee accurate CORS metadata at the responding hop.

### 7.2. What Happens with a URL-Only Cache Key?

If a CDN caches the response with `Access-Control-Allow-Origin: https://app-a.example.test` and serves it to app B without keying on `Origin`:

- App B receives the response yet **browser CORS checks fail**, breaking the app even though the backend returned `200`.
- An unauthorized origin might receive wrong CORS metadata if key/normalization logic is broken.
- Confusing discrepancy between CDN logs, browser console, and origin logs: CDN shows HIT while browser JavaScript is blocked.
- Worse still if the origin echoes `Origin` without an allowlist alongside credentials and unguarded caching: CORS misconfiguration combined with missing auth controls can contribute to data exposure.

**`Vary: Origin` is the right step when responses pick CORS headers per `Origin`**; yet it never replaces a server-side allowlist or access control.

### 7.3. `Access-Control-Allow-Origin: *` vs. Dynamic Echo

If a resource is truly public, uses no credentialed CORS, and the origin always emits:

```http
Access-Control-Allow-Origin: *
```

then `Access-Control-Allow-Origin` never changes with `Origin`. In that case `Vary: Origin` may be unnecessary for CORS header selection. However, if the origin **sometimes** returns wildcard and **sometimes** echoes or omits per `Origin`, manage those variations properly.

**Never use wildcard to allow reading credentialed responses**, and never treat CORS as proof of authentication. Browser CORS checks do not protect an API against non-browser HTTP clients.

### 7.4. Requirements for a Safe Dynamic `Origin` Allowlist

1. Parse `Origin` per origin semantics: scheme + host + port and applicable rules.
2. Allow only explicitly configured web origins; avoid loose substring checks like `endsWith("example.test")`.
3. When allowlist matches, emit the matching `Access-Control-Allow-Origin`.
4. If response metadata changes per `Origin` and may be shared-cached, emit `Vary: Origin`.
5. For credentialed requests, configure `Access-Control-Allow-Credentials` and cookie/auth controls properly; never equate CORS with authorization.
6. Inspect cached CDN variants and test with **different and missing** `Origin` headers.
7. Account for opaque `Origin: null` and preflight behavior if applicable.
8. Never stuff raw tokens/cookies into URLs just to "simplify cache keys."

### 7.5. Preflight Cache Differs from HTTP Response Cache

CORS preflight typically sends `OPTIONS` with fields:

```http
OPTIONS /v1/items HTTP/1.1
Host: api.example.test
Origin: https://app-a.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

Browsers maintain a dedicated **CORS-preflight cache** controlled by `Access-Control-Max-Age`, distinct from HTTP caching of `GET`. Never try to fix preflight issues with `Cache-Control: max-age` on GET responses, nor treat GET's `Vary: Origin` as a complete preflight cache key. If an HTTP intermediary caches `OPTIONS` under special rules, analyze `OPTIONS` method/response semantics and relevant headers rather than conflating it with `GET`.

### 7.6. Testing CORS with `curl` Does Not Prove Browser Read Access

```bash
curl -i \
  -H 'Origin: https://app-a.example.test' \
  https://api.example.test/public/catalog
```

`curl` displays response headers and body, yet **does not enforce browser CORS checks like JavaScript `fetch`**. Use `curl` to inspect `Vary`/`Access-Control-Allow-Origin`, paired with Browser DevTools to verify in-browser behavior. An HTTP `200` via `curl` does not prove any web origin can read that response in browser JavaScript.

## 8. `Vary: Cookie` and `Vary: Authorization` Are Not Security Mechanisms

### 8.1. Severity When Data Is User-Specific

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Authorization
Content-Type: application/json

{"user":"A","account":"demo"}
```

A developer might think: "Because we set `Vary: Authorization`, the CDN will never serve A's data to B." That reasoning is **not safe enough**:

- `Vary` is purely **HTTP request-header matching** in caches; it does not verify which user owns a bearer token.
- `public` can open shared caching on authenticated exchanges under specific standard-permitted conditions.
- A reverse proxy/CDN might apply a wrong custom cache key, drop `Vary`, normalize poorly, or reuse entries at another tier.
- Raw tokens can leak into cache-key metadata/logs if carelessly configured.
- Token rotation, logout, permission revocation, and tenant isolation are not solved by `Vary`.
- If origin auth is flawed, accurate cache matching cannot prevent serving another user's body.

**If a response holds user/tenant-specific data, design to avoid shared caching by default unless an explicit, audited isolation architecture is in place.**

### 8.2. `private` and `no-store` Answer Different Questions

```http
Cache-Control: private, no-cache
Vary: Authorization
ETag: "profile-user-a-v7"
```

A private browser cache may store if eligible, while a shared cache **must not store full unqualified private responses**. `no-cache` requires validation before reuse. `Vary: Authorization` may add request-matching granularity inside a private cache; it **does not make the response shared-cache-safe**.

If a response is too sensitive even for browser storage:

```http
Cache-Control: no-store
```

HTTP caches must not store it. Never use `Vary: Authorization` as pseudo-"encryption." Server-side authentication/authorization and client state hygiene remain mandatory.

### 8.3. `Vary: Cookie` Causes Variant Explosion

`Cookie` headers commonly bundle many representation-unrelated cookies:

```http
Cookie: session=demo-a; theme=dark; analytics=abc; ab_bucket=2
```

If a response emits `Vary: Cookie`, requests with differing tracking cookies generate huge combinations, slashing hit ratios and bloating metadata/storage. For genuinely public content, prefer **versioned or normalized paths/queries** for meaningful variants rather than stuffing the whole `Cookie` header into shared keys unnecessarily.

**Never log raw `Cookie` or `Authorization` headers** to debug `Vary` cache keys; apply redaction/opaque IDs per security policy.

### 8.4. `Set-Cookie` Does Not Universally Forbid Caching Under HTTP

`Set-Cookie` in a response is not an implicit universal `Cache-Control: no-store`. Some CDN vendors bypass by default, yet behaviors differ. If a personalized cached response carrying `Set-Cookie` is replayed to another user, the impact can be severe.

Therefore classify bodies and response metadata explicitly: login/session-specific responses should use `no-store` or an appropriate `private` policy, rather than hoping caches "guess" intent from cookies.

### 8.5. CORS and Authorization Are Two Separate Boundaries

A response:

```http
Access-Control-Allow-Origin: https://app-a.example.test
Vary: Origin
```

does not authenticate users. It governs **web browser cross-origin read restrictions** in CORS scenarios. Authorization must be enforced at the application/server/API gateway. Conversely, a properly authenticated API will still fail in browser apps if `Vary: Origin`/ACAO are broken.

### 8.6. Tenant Isolation Is Not Merely `Vary: X-Tenant-Id`

A request:

```http
GET /reports/latest HTTP/1.1
Host: api.example.test
X-Tenant-Id: tenant-a
```

does not make client-sent `X-Tenant-Id` a trusted identity. If the origin trusts an unvalidated header from the client while the CDN keys on raw values, an attacker can manipulate tenant selection.

Use an **authenticated tenant context** established at the trust boundary, then design cache partitioning accordingly or forbid shared caching. `Vary: X-Tenant-Id` grants no permissions and verifies no header provenance.

### 8.7. Variant Mix-Up Is a Security Incident When PII Is Involved

If a CDN returns user A's profile to user B—whether due to missing `Vary`, bad key normalization, or flawed auth forwarding—handle it as a **security incident**: temporarily bypass caching on the route, purge affected entries, assess exposure scope, fix authorization/response policies, and add multi-identity tests.

Never keep chasing HIT ratio on a route exhibiting cross-user leakage risk.

## 9. `Vary` Does Not Replace `Cache-Control`, Freshness, or Validators

### 9.1. `Vary` Match Does Not Mean Cacheable

Response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: no-store
Content-Language: vi

{"title":"Catalog"}
```

Even if the next request also sends `Accept-Language: vi`, caches **must not store** a `no-store` response. Matching rules matter only when a valid stored response exists.

### 9.2. `private` Limits Shared Storage

```http
Cache-Control: private, max-age=60
Vary: Accept-Language
```

Browser/private caches can store and select language variants if eligible. Shared caches must not store full unqualified private responses. `Vary` does not override `private`.

### 9.3. `no-cache` Allows Storage Yet Forces Validation

```http
Cache-Control: public, no-cache
Vary: Accept-Language
ETag: "catalog-vi-v2"
```

A CDN may store the `vi` variant if eligible, yet before reuse it must achieve **successful validation**. For an `en` request, first match the `en` variant: **never use the `vi` validator to treat `en` as validated**.

### 9.4. `max-age` and `Age` Apply to the Selected Variant

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 30
Cache-Control: public, max-age=120
Vary: Accept-Language
```

If the incoming request matches the variant, a current age around 30 seconds can be fresh. If it fails `Vary`, the ~90 seconds of remaining TTL **grants no permission to serve that entry**.

Response age and freshness lifetime must be computed per HTTP caching rules, not just `max-age − Age` across multi-hop/clock-skewed paths. And a fresh entry still requires validation if the request carries `Cache-Control: no-cache`.

### 9.5. `must-revalidate` Does Not Fix Wrong Selection

```http
Cache-Control: public, max-age=60, must-revalidate
Vary: Accept-Language
```

Once a variant turns stale, the cache must validate successfully before reuse per the restriction. Yet **even while fresh**, it still must match `Vary` accurately. `must-revalidate` does not mean "the cache checks language/tenant with the origin before every HIT."

### 9.6. `Vary: *` with a Long `max-age`

```http
Cache-Control: public, max-age=86400
Vary: *
```

`max-age` cannot make `Vary` matching succeed. Caches must not reuse this stored response via normal reuse rules on the next request. Still, `Vary: *` **is not equivalent to `no-store`**, nor is it an invalidation API.

### 9.7. Overall Reuse Filter Pipeline

```mermaid
flowchart TD
    A["HTTP request arrives at cache"] --> B{"Stored response with matching primary key?"}
    B -- "No" --> M["MISS: forward/fetch"]
    B -- "Yes" --> C{"Storage scope and auth policy valid?"}
    C -- "No" --> M
    C -- "Yes" --> D{"Vary fields match stored request?"}
    D -- "No" --> M
    D -- "Yes" --> E{"Request/response directives permit reuse?"}
    E -- "No" --> V["Validate/fetch or error per rules"]
    E -- "Yes" --> F{"Response fresh by Age/lifetime?"}
    F -- "Yes" --> H["May return stored response"]
    F -- "No" --> S{"Valid stale allowance?"}
    S -- "Yes" --> T["May serve stale per policy"]
    S -- "No" --> V
```

This diagram is conceptual; implementations may combine checks or reorder steps, yet **must never skip a required gate** merely because another gate passed.

## 10. Revalidation: `ETag`, `304`, and `Vary` Must Refer to the Same Representation

### 10.1. Three Variants Can Have Three Validators

Consider the same `GET /catalog`:

| Stored Variant | Request Producing Variant | `ETag` |
| --- | --- | --- |
| Vietnamese, gzip | `Accept-Language: vi` + `Accept-Encoding: gzip` | `"catalog-vi-gzip-v3"` |
| Vietnamese, identity | `Accept-Language: vi`, no `Accept-Encoding` | `"catalog-vi-identity-v3"` |
| English, gzip | `Accept-Language: en` + `Accept-Encoding: gzip` | `"catalog-en-gzip-v3"` |

All three might carry:

```http
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=60
```

Yet **conditional requests must match the selected representation**, not just the URI.

### 10.2. Correct Conditional GET for Variant `vi+gzip`

Stored response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
ETag: "catalog-vi-gzip-v3"
```

When stale, the cache can send:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept-Language: vi
Accept-Encoding: gzip
If-None-Match: "catalog-vi-gzip-v3"
```

Origin confirms unchanged:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-gzip-v3"
```

`304` **carries no representation content**. The cache updates metadata on the stored response of the **matching variant** per HTTP rules, then may reuse the stored encoded body if conditions allow.

### 10.3. Never Validate `en` Using `vi`'s ETag

Mistake:

```text
New request: Accept-Language=en, Accept-Encoding=gzip
Stored body: vi, gzip
Stored ETag: "catalog-vi-gzip-v3"

Cache forwards: If-None-Match: "catalog-vi-gzip-v3"
Cache receives: 304 or some status
Cache returns: vi body to en request
```

The cache already failed **at variant selection**. No `304` status can legitimize serving a different-language body when selection/validator did not match. The origin must also select the proper representation before evaluating preconditions.

### 10.4. `304` When Response `Vary` Changes

Suppose after deployment the server starts varying by `Accept-Encoding` whereas previously it varied only by `Accept-Language`. Caches might receive `304` with different metadata than before.

**Do not blindly merge headers and reuse arbitrary stored variants.** Caches must obey rules for updating stored responses upon validation, including identifier/ETag matching, updated fields, representation selection, and `Cache-Control`. A `304` response is not a declaration that "all variants of this URI are unchanged."

During major rollouts, purging/versioning and regression tests prevent entries cached under an old negotiation contract from being misselected.

### 10.5. Strong/Weak ETags and Content Codings

`ETag: "v1"` is a strong validator; `ETag: W/"v1"` is a weak validator. `If-None-Match` in conditional GET uses weak comparison under HTTP semantics. Where byte-level identity and Range/`If-Range` matter, weak validators have limitations.

Gzip bytes differ from identity bytes; a clean, safe habit to learn is giving **distinct strong ETags per encoding**. Production systems may use weak validators and valid representation semantics, yet never blindly assign the same strong ETag to compressed and uncompressed bytes regardless of the rules.

### 10.6. `Last-Modified` and Content Variants

If an origin uses `Last-Modified`/`If-Modified-Since`, it still must pick the representation per `Vary`. A shared timestamp across languages/encodings may fail to distinguish variants strongly, even though HTTP defines semantics for time-based validators.

If a request carries both `If-None-Match` and `If-Modified-Since`, the server must apply HTTP **precondition precedence**, never arbitrarily returning `304` if "either one matches."

### 10.7. Origin Returns a New `200` After Validation

If the version changes and the origin returns:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-en-gzip-v4"
Content-Language: en
Content-Encoding: gzip
```

the cache must store/process the new representation under the right key/scope/metadata. Never keep serving an old stale variant simply because the path matches.

### 10.8. `304` at Origin vs. `200` at Client

```mermaid
sequenceDiagram
    participant B as Browser with no stored body
    participant C as CDN holding vi+gzip variant
    participant O as Origin
    B->>C: GET /catalog, vi + gzip
    C->>C: Match primary key and Vary
    C->>O: GET vi+gzip + If-None-Match v3
    O-->>C: 304, matching Vary and ETag
    C->>C: Update metadata on exact stored variant
    C-->>B: 200 + stored gzip body
```

There is no contradiction if the CDN gets `304` and replies `200` with its stored body to a client lacking a local copy. If the browser already holds the matching variant body, the browser itself can handle `304`. **Always separate upstream and downstream HTTP exchanges.**

## 11. Methods, Statuses, Redirects, and HTTP Versions Still Obey `Vary`

### 11.1. GET Is the Main Example, Yet Method Remains Part of Cache Identity

| Method/Status | Notable Detail |
| --- | --- |
| `GET 200` | Common case storing full representations and `Vary` matching |
| `HEAD 200` | No body; metadata may interact with stored GET conditionally |
| `GET 206` | Partial representations require strict Range/ETag/content-coding/variant handling |
| `GET 301/308` | Redirect response can be stored; `Vary`/`Location` may depend on request |
| `GET 404` | Negative caching can occur; error language/authorization still need scoping |
| `POST 200/201` | Cached only under specific conditions; never treat all POST responses like GET representations |
| `OPTIONS` | Distinct method semantics; CORS preflight cache differs from HTTP GET cache |
| `401/403` | Error responses can contain identity data; avoid careless shared caching |
| `5xx` | Error/serve-stale policies require separate handling; `Vary` never grants fallback permission |

A cache must never answer a `POST` with a stored GET JSON body just because the URI matches; `Vary` does not override method semantics. Unsafe methods also trigger HTTP invalidation rules; never substitute `Vary` for transaction/idempotency design.

### 11.2. Redirects Can Vary by Language

Origin picks a redirect:

```http
HTTP/1.1 302 Found
Location: /vi/start
Vary: Accept-Language
Cache-Control: public, max-age=60
```

For `Accept-Language: en`, the origin might pick `Location: /en/start`. A cache ignoring `Vary` can redirect English clients to `/vi/start`. When clients follow `Location`, they issue a **new request** with a distinct target URI.

### 11.3. Negative Caching and Translated Errors

`GET /products/42` returns `404 Not Found` with `Content-Language: vi` and `Vary: Accept-Language`. If a compliant cache stores that `404`, the error body itself is a selected representation. Never serve a Vietnamese error to an English user ignoring variation, and never let account A's cached `404` leak resource existence for account B.

### 11.4. `Vary` with Range/`206`

When a request includes `Range` and the server supports partial content, representations across `Accept-Encoding` can change **byte counts and offset meanings**. Splicing partial ranges from gzip and identity, or from two different strong validators, produces corrupted responses.

`Vary` matching is part of representation selection, yet caches must also honor `Content-Range`, validators, range merging, and method/status rules. Never stitch arbitrary `206` responses sharing a URL into one file.

### 11.5. Do HTTP/2 and HTTP/3 Change `Vary` Semantics?

**No.** HTTP/1.1 uses textual start lines/headers; HTTP/2 uses pseudo-headers such as `:method`/`:authority` and HPACK; HTTP/3 uses QUIC streams/QPACK. `Vary` still lists **HTTP request header fields** driving selection.

Lowercase header names on h2/h3 never make `Vary: Accept-Language` differ from `vary: accept-language`. Never confuse HPACK/QPACK (header compression) with `Content-Encoding` (representation coding).

### 11.6. Proxies Can Transform Responses

A CDN may compress, transcode images to modern formats, or resize via Client Hints. Whenever an intermediary generates **representation variants** itself, it must preserve accurate metadata, cache keys, `Vary`, and negotiation semantics.

For instance, responsive images choosing format from `Accept` or `DPR`/`Width` Client Hints (when applicable) require matching selection and caching strategies. Never tack on dozens of arbitrary `Vary` dimensions just to disable reuse; weigh performance and security deliberately.

## 12. Performance and Operations: `Vary` Can Multiply Cache Entries

### 12.1. Variant Cardinality

If a resource varies over:

- 5 language groups,
- 3 content codings,
- 4 experiment buckets,
- 2 themes,

then a cache may need to manage up to:

```text
5 × 3 × 4 × 2 = 120 variants / primary key
```

That is the theoretical cross-product; real traffic distributions, cache policies, evictions, and normalizations dictate actual stored entries.

**Consequences:** lower HIT ratio, higher memory/disk metadata overhead, more origin MISSes, easier revalidation stampedes, and trickier key debugging.

### 12.2. Fields Prone to Cardinality Explosion

| Request Field | Why Values Proliferate | Consideration |
| --- | --- | --- |
| `Accept-Language` | Vast locale lists/q-value combinations | Normalize into actually supported languages or URIs |
| `Accept-Encoding` | gzip/br/identity and preference combos | CDNs can normalize codings safely |
| `User-Agent` | Countless device/browser versions | Avoid varying on raw `User-Agent` unnecessarily |
| `Cookie` | Sessions, analytics, A/B, tracking | Do not shared-cache user data; keep raw cookies out of keys/logs |
| `Authorization` | Nearly unique per token | Do not rely on as default shared-caching strategy |
| `Origin` | Many web origins, ports | Strict allowlist and `Vary` when dynamic ACAO applies |
| Client Hints | Device/DPR/Width/bandwidth... | Normalize buckets and monitor storage budget |
| `X-Request-Id` | Unique per request | **Never `Vary`** if it does not alter representation |

### 12.3. How to Optimize Without Breaking Semantics

1. `Vary` strictly on **fields that actually change the selected representation**.
2. If URLs can cleanly encode language/format/variant contracts, consider **distinct resource URLs**.
3. Normalize values per field semantics (never reorder q-values arbitrarily or strip security contexts).
4. Separate public shared-cacheable bodies from personalized metadata/sessions.
5. Leverage battle-tested CDN features for accurate compression/negotiation/variants.
6. Monitor per-variant HIT/MISS, evictions, bytes, and cache-key dimensions.
7. Maintain regression tests covering absent fields, wildcards, q-values, encodings, and multi-user/tenant requests.
8. When updating a `Vary` contract, plan rollout/purging for stale stored entries.

### 12.4. Do Not Optimize by Recklessly Dropping `Vary`

Dropping `Vary: Accept-Encoding` to lift HIT ratio can feed clients raw gzip bytes unexpectedly. Dropping `Vary: Origin` with dynamic ACAO breaks CORS. Dropping `Vary: Accept-Language` serves users the wrong language.

**Variant correctness and access isolation outrank HIT ratio.** If cache keys grow too large, evolve the representation strategy rather than deleting dimensions that genuinely alter the response.

### 12.5. `Vary: *` Can Be Intentional, at High Cost

With `Vary: *`, caches fail `Vary` matching for future requests. This removes ordinary reuse benefits, unlike high-cardinality `Vary` fields. Never apply it as a "security fix" in place of authentication, `no-store`, or `private`.

## 13. Diagnosing `Vary` Mismatches: Inspect the Right Hop and Variant

### 13.1. Why Status Code Alone Is Never Enough

A browser seeing `200 OK` can still receive the **wrong body** (Vietnamese instead of English, gzip instead of identity). A CDN logging `HIT` can still pick the wrong variant if custom keys/normalization are broken. Conversely, steady `MISS`es are not automatically bugs; they may reflect diverse variants, `Vary: *`, `no-store`, or vendor bypasses.

Inspect **request fields, selected representation metadata, stored entry, cache tier, and policy** together.

### 13.2. Minimum Diagnostic Data Set

| Group | Collect | Avoid Confusing |
| --- | --- | --- |
| Request | Method, full target URI, `Accept-Language`, `Accept-Encoding`, `Origin` | Pathname only |
| Security | Redacted auth state/tenant scope identifiers | Logging raw tokens/cookies |
| Response | Status, `Vary`, `Content-Language`, `Content-Encoding`, `Content-Type`, `ETag` | Body text only |
| Cache | `Cache-Control`, `Age`, `Cache-Status`, custom key policy | Assuming HIT equals correctness |
| Revalidation | Conditional request fields, upstream `304`/`200` | Assuming `304` applies to all variants |
| Source | Chosen origin handler, language/encoding selection, version | Assuming fresh `Date` equals fresh data |
| Timing | TTFB, origin upstream latency, bytes | Treating `Age` as milliseconds |

### 13.3. A Real-World Bug Trace

```text
Request 1:
  GET https://api.example.test/catalog
  Accept-Language: vi

Origin response 1:
  Vary: Accept-Language
  Content-Language: vi
  ETag: "catalog-vi-v1"
  Body: {"title":"Catalog"}

Request 2:
  GET https://api.example.test/catalog
  Accept-Language: en

CDN response 2 (BUG):
  X-Cache: HIT
  Content-Language: vi
  ETag: "catalog-vi-v1"
  Body: {"title":"Catalog"}
```

What to investigate:

1. Did the origin actually emit `Vary: Accept-Language` across **all code branches**?
2. Does CDN custom cache-key config drop language or override `Vary`?
3. Are multi-tier shield/edge caches running mismatched policies?
4. Did a reverse proxy transform body/headers after caching?
5. Are pre-deploy stored entries missing `Vary` still sitting in cache?
6. Did the `en` request hit the exact host/query/path, or follow a redirect?
7. Is a service worker/browser local cache serving an older body?
8. Do `ETag`s separate variants; if `304` occurred, were preconditions/metadata merging accurate?

### 13.4. Observation Tools

- `curl -i`: read headers + body of a single HTTP exchange.
- `curl -v`: inspect outbound request headers, redirects/proxies, and connection details.
- `curl -w`: measure timing/bytes; **does not directly report HTTP cache freshness**.
- Browser DevTools Network: request fields, `Vary`, `Content-Language`/`Content-Encoding`, "from memory/disk cache", response payload.
- `Cache-Status` (if present): caching hop telemetry; vendors may emit `X-Cache`/`CF-Cache-Status`.
- Origin/edge logs: redacted cache keys/variant IDs, upstream statuses, and request correlation.

Not every CDN/browser emits identical diagnostic headers; **absence of `Age` or `Cache-Status` does not prove absence of a cache**.

### 13.5. Browser Cache vs. Service Worker

Browsers maintain a private HTTP cache; service workers can run custom Cache API code. A service worker using a flawed URL-only Cache API key can return a Vietnamese body to an English request even when the origin sets `Vary` properly.

When debugging, identify **which tier served the response**: browser HTTP cache, service worker application cache, CDN edge, CDN shield, reverse proxy, or origin. `Vary` in HTTP caching cannot automatically fix buggy custom JavaScript cache code.

### 13.6. Cache Poisoning and Cache Deception

Attackers may manipulate cache behavior through:

- Unusual request headers causing the origin to generate a different representation while the cache key ignores that input.
- Unvalidated `Host`/forwarded headers causing URLs/redirects/content to diverge between origin and proxy.
- Cache deception: paths/resources looking like static public files while the backend serves authenticated data.
- Header normalization discrepancies between frontend cache and backend.
- Query parameters or content negotiation affecting output while omitted from the key.

**Never rely on `Vary` as your sole defense against cache poisoning.** Solid design needs trusted routing, consistent HTTP message parsing, accurate query/keys, authentication/authorization, proper `Cache-Control`, and cache purge/incident readiness.

### 13.7. Upon Discovering a Cross-User Leak

If user B receives user A's data from a cache, prioritize:

1. Temporarily bypass or disable shared caching on the route per runbook.
2. Purge affected entries/variants/regions; monitor purge propagation.
3. Determine scope of affected users/tenants, timeframe, resource types, and status codes.
4. Inspect **previously stored** response policies, not only current origin headers.
5. Audit auth forwarding, trusted headers, `Vary`/URI/tenant keys, and CDN overrides.
6. Check application-level caches like Redis, service workers, and browser session state.
7. Fix policy/authorization; add regression tests across multiple identities and valid/invalid credentials.
8. Keep raw tokens/PII out of diagnostic logs; follow organizational incident protocols.

## 14. Practice with `curl` and Browser DevTools

### 14.1. Testing Language Variants on a Permitted Endpoint

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  https://example.com/catalog

curl -i -H 'Accept-Language: en' \
  https://example.com/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "https://example.com/catalog"
curl.exe -i -H "Accept-Language: en" "https://example.com/catalog"
```

`example.com/catalog` is an illustrative URI and is not guaranteed to exist or emit `Vary`. Use the localhost lab below for deterministic results. On permitted systems, compare `Vary`, `Content-Language`, body, and `ETag`.

### 14.2. Testing `Accept-Encoding`

```bash
curl -i --compressed \
  -H 'Accept-Language: vi' \
  https://example.com/catalog

curl -i -H 'Accept-Encoding: identity' \
  https://example.com/catalog
```

`curl --compressed` requests a supported coding and typically auto-decompresses the body for display. Never mistake decompressed `curl` output as proof that the server omitted `Content-Encoding: gzip`. Inspect response headers and transfer bytes/telemetry to tell them apart.

Never send `-H 'Accept-Encoding: gzip'` and attempt to parse raw binary bytes as plain JSON text without decompression.

### 14.3. Testing `Origin` and CORS Metadata

```bash
curl -i \
  -H 'Origin: https://app-a.example.test' \
  https://example.com/api/public

curl -i \
  -H 'Origin: https://app-b.example.test' \
  https://example.com/api/public
```

Observe `Vary: Origin` and `Access-Control-Allow-Origin`. `curl` does not enforce browser CORS policy; test separately in browser JavaScript when validating web-app behavior.

### 14.4. Timing Measurements Do Not Equal Cache HITs

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

This measures timing/bytes without revealing CDN keys or `Vary` matching. A fast origin or HTTP/3/QUIC connection can deliver low TTFB without any cached response reuse.

### 14.5. Testing `no-cache` Requests and ETags

```bash
curl -i -H 'Cache-Control: no-cache' \
  -H 'Accept-Language: vi' \
  https://example.com/catalog

curl -i -H 'If-None-Match: "catalog-vi-v1"' \
  -H 'Accept-Language: vi' \
  https://example.com/catalog
```

A `no-cache` request mandates validation before reuse. Manual `If-None-Match` issues a conditional GET, yet **standard `curl` keeps no persistent HTTP response cache across independent runs**, so receiving `304` does not mean `curl` holds a stored body to assemble JSON.

### 14.6. Browser DevTools Checklist

1. Uncheck "Disable cache" when inspecting natural browser caching.
2. Load the same URI with `vi` and `en` in clean test contexts.
3. Record actual request `Accept-Language`/`Accept-Encoding`/`Origin`, rather than guessing from browser locale.
4. Record response `Vary`, `Content-Language`, `Content-Encoding`, `Access-Control-Allow-Origin`, and `ETag`.
5. Compare transferred bytes, initiator, and "from disk/memory cache" vs. network fetches.
6. Test requests with headers present and omitted to ensure zero mixing.
7. If a CDN sits in front, check `Cache-Status`/vendor metrics and origin logs.
8. Test normal reload vs. hard reload; they can inject different request `Cache-Control`/conditional headers.
9. Verify whether a service worker intercepts requests.
10. Use mock identities; keep raw cookies/tokens out of shared screenshots.

### 14.7. `HEAD` Does Not Replace `GET`

`curl -I` sends `HEAD`, not `GET` with a hidden body. HEAD responses carry distinct semantics and can update stored GET metadata under certain conditions, yet **cannot prove a GET body variant was cached or reused**. Use `GET` to verify payloads and content encodings.

### 14.8. Entry Diagnostic Worksheet

| Field | Stored Entry | New Request |
| --- | --- | --- |
| Method + URI | `GET https://api.example.test/catalog` | Same URI |
| `Vary` | `Accept-Language, Accept-Encoding` | Read from stored response |
| `Accept-Language` | `vi` | `en` |
| `Accept-Encoding` | `gzip` | `gzip` |
| `ETag` | `"catalog-vi-gzip-v2"` | Absent or different |
| `Age` / `max-age` | 30 / 120 seconds | Not yet decisive |
| Security scope | Public | Public |

**Conclusion:** Fails `Vary` match because language `vi != en`. **Age 30 seconds being under TTL 120 seconds cannot rescue a variant mismatch.** The cache must locate the matching `en` variant or forward/fetch/validate per rules.

## 15. Java HttpServer Lab: Four Variants and `Origin`-Based CORS

This lab uses **JDK 11+** and `com.sun.net.httpserver.HttpServer`, listening strictly on `127.0.0.1:8100`. It serves four selected representations of `/catalog`, demonstrating `Vary` and per-variant ETags. Endpoints:

| Route | Policy | Content |
| --- | --- | --- |
| `GET /catalog` | `public, max-age=60`; `Vary: Accept-Language, Accept-Encoding` | 2 languages × 2 content codings |
| `GET /cors` | `public, max-age=60`; `Vary: Origin` | Fixed public body, ACAO only for allowlisted origins |
| `GET /profile` | `no-store` | JSON profile keyed by fake bearer token, no shared caching |
| `POST /control/version-up` | `no-store` | Bumps version and changes catalog body/ETags |
| Unauthorized, unknown route, wrong method | `401`/`404`/`405`, `no-store` | Avoid caching demo errors |

**Mandatory limitations:** `Bearer demo-a` and `Bearer demo-b` are educational strings only, **not production authentication**. The server lacks TLS, real authorization, session management, persistent storage, rate limits, and a full HTTP negotiation parser. **Run on loopback only**; never expose to the Internet or supply real personal data/tokens.

### 15.1. Creating `VaryLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.zip.GZIPOutputStream;

public class VaryLab {
    private static final AtomicInteger VERSION =
            new AtomicInteger(1);
    private static final AtomicInteger ORIGIN_REQUESTS =
            new AtomicInteger();

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8100), 0);
        server.createContext("/", VaryLab::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println("Lab: http://127.0.0.1:8100");
    }

    private static void handle(HttpExchange x) throws IOException {
        int n = ORIGIN_REQUESTS.incrementAndGet();
        x.getResponseHeaders().set(
                "X-Lab-Origin-Requests", Integer.toString(n));

        try {
            String path = x.getRequestURI().getPath();
            String method = x.getRequestMethod();

            if ("/control/version-up".equals(path)) {
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                if (!"POST".equals(method)) {
                    x.getResponseHeaders().set("Allow", "POST");
                    sendJson(x, 405, "{\"error\":\"post_only\"}");
                    return;
                }
                int version = VERSION.incrementAndGet();
                sendJson(x, 200,
                        "{\"new_version\":" + version + "}");
                return;
            }

            if (!"GET".equals(method)) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            switch (path) {
                case "/catalog":
                    catalog(x);
                    break;
                case "/cors":
                    cors(x);
                    break;
                case "/profile":
                    profile(x);
                    break;
                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    private static void catalog(HttpExchange x)
            throws IOException {
        String requestedLanguage = x.getRequestHeaders()
                .getFirst("Accept-Language");
        String requestedEncoding = x.getRequestHeaders()
                .getFirst("Accept-Encoding");

        // Accepts exact vi/en and gzip/identity only for the lab.
        // NOT a full Accept-* parser supporting q-values.
        boolean vi = requestedLanguage != null
                && "vi".equalsIgnoreCase(requestedLanguage.trim());
        boolean gzip = requestedEncoding != null
                && "gzip".equalsIgnoreCase(requestedEncoding.trim());

        String language = vi ? "vi" : "en";
        String coding = gzip ? "gzip" : "identity";
        int version = VERSION.get();
        String etag = "\"catalog-" + language + "-" +
                coding + "-v" + version + "\"";

        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=60");
        x.getResponseHeaders().set(
                "Vary", "Accept-Language, Accept-Encoding");
        x.getResponseHeaders().set("ETag", etag);

        // Illustrates exact single-ETag matching only.
        if (etag.equals(x.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            x.sendResponseHeaders(304, -1);
            return;
        }

        String title = vi ? "Catalog (VI)" : "Catalog";
        String json = "{\"language\":\"" + language +
                "\",\"title\":\"" + title +
                "\",\"version\":" + version + "}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Content-Language", language);

        if (gzip) {
            bytes = compressGzip(bytes);
            x.getResponseHeaders().set(
                    "Content-Encoding", "gzip");
        }
        sendBytes(x, 200, bytes);
    }

    private static void cors(HttpExchange x)
            throws IOException {
        String origin = x.getRequestHeaders()
                .getFirst("Origin");
        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=60");
        x.getResponseHeaders().set("Vary", "Origin");

        if ("https://app-a.example.test".equals(origin)
                || "https://app-b.example.test".equals(origin)) {
            x.getResponseHeaders().set(
                    "Access-Control-Allow-Origin", origin);
        }

        // Public body containing zero user/tenant data.
        sendJson(x, 200, "{\"category\":\"public-demo\"}");
    }

    private static void profile(HttpExchange x)
            throws IOException {
        String bearer = x.getRequestHeaders()
                .getFirst("Authorization");
        x.getResponseHeaders().set(
                "Cache-Control", "no-store");

        if ("Bearer demo-a".equals(bearer)) {
            sendJson(x, 200, "{\"user\":\"A\",\"demo\":true}");
        } else if ("Bearer demo-b".equals(bearer)) {
            sendJson(x, 200, "{\"user\":\"B\",\"demo\":true}");
        } else {
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
        }
    }

    private static byte[] compressGzip(byte[] input)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(bytes)) {
            gzip.write(input);
        }
        return bytes.toByteArray();
    }

    private static void sendJson(
            HttpExchange x, int code, String json)
            throws IOException {
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        sendBytes(x, code,
                json.getBytes(StandardCharsets.UTF_8));
    }

    private static void sendBytes(
            HttpExchange x, int status, byte[] body)
            throws IOException {
        // Content length equals actual wire byte count.
        x.sendResponseHeaders(status, body.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(body);
        }
    }
}
```

### 15.2. Compiling and Running

Save the source into `VaryLab.java` **in the learner's own exercise folder**; no need to place source files inside the Markdown lesson folder.

```bash
javac VaryLab.java
java VaryLab
```

Stop the process with `Ctrl+C`. The JDK must include `jdk.httpserver`; some modular environments require `--add-modules jdk.httpserver` when compiling/running. If port 8100 is already occupied, change the port in code and test URLs.

### 15.3. Why Does the Code Produce Four Catalog Variants?

Minimal requests:

```text
Accept-Language: vi + Accept-Encoding: gzip  -> vi / gzip
Accept-Language: vi + no Accept-Encoding     -> vi / identity
Accept-Language: en + Accept-Encoding: gzip  -> en / gzip
Accept-Language: en + no Accept-Encoding     -> en / identity
```

Vietnamese/English bodies differ; gzip/identity bytes differ too. `ETag` separates both language and coding, enabling conditional requests against the exact **selected representation**.

**Note:** The lab server defaults to `en` and `identity` for values that do not exactly match `vi` or `gzip`. This is an **explicitly documented limitation**, not a production parser for `Accept-Language`/`Accept-Encoding`. For example, `Accept-Encoding: gzip;q=0` will skip gzip. However, other valid header lists also fall back to default; never copy this logic into production.

### 15.4. Why Does `/cors` Carry `Vary: Origin`?

The response body is always public and identical, yet `Access-Control-Allow-Origin` changes with request `Origin` when allowlisted. `Vary: Origin` instructs caches to separate CORS metadata. For un-allowlisted origins, the lab emits no ACAO; **this is not an authentication endpoint**.

No credentialed CORS exists in the lab; never use `Access-Control-Allow-Credentials` or real tokens/cookies. In-browser CORS never replaces server-side authorization.

### 15.5. Why Does `/profile` Use `no-store` Instead of Just `Vary: Authorization`?

The response contains demo user A/B info, so we **do not want HTTP caches storing the body**. `no-store` states the storage policy directly. `Vary: Authorization` does not by itself prove cache keys/isolation are safe; a buggy shared cache key can still return the wrong user.

In production, a profile endpoint needs real authentication/authorization, TLS, session hygiene, log redaction, and data retention policies. Demo tokens are plain strings, unsafe outside loopback.

### 15.6. Limitations of the Lab

1. **This is an origin server, not an HTTP cache**: it does not store, select, or reuse cached entries.
2. It emits neither `Age` nor `Cache-Status` and logs no hits/misses: those belong to caching intermediaries/browsers.
3. `X-Lab-Origin-Requests` merely counts GET/POST calls hitting the origin; a cache might replay old header counts on HIT responses.
4. `If-None-Match` compares only **one exact strong ETag string**, without parsing ETag lists, `*`, weak comparison, or full precedence.
5. `304` has no body; the lab includes `Vary`, `Cache-Control`, and `ETag` suitable for validation demos.
6. Does not fully parse `Accept-Language`, `Accept-Encoding`, q-values, wildcard codings, or content negotiation.
7. `gzip` bytes are genuinely compressed using `GZIPOutputStream`, rather than slapping a `Content-Encoding` header onto identity JSON.
8. `sendResponseHeaders(status, body.length)` passes compressed **byte count**, not `String.length()`.
9. `/cors` demonstrates an allowlist of two mock origins only, without preflight or production credentialed CORS logic.
10. Lacks TLS, rate limiting, production auth, input limits, persistent storage, and request collapsing.
11. Version-up uses **POST** because it mutates state; GET must never be used to bump versions.
12. Uses sample data and fake bearer tokens only; never deploy to the Internet or supply real credentials.

## 16. Hands-On with the Lab: Comparing Body, ETag, `Vary`, and CORS

Assume `VaryLab` is running at `http://127.0.0.1:8100` in terminal one. Open terminal two to invoke `curl`. **Every direct GET here hits the Java origin**; the lab includes no browser/CDN HTTP response cache. Hence do not conclude HIT/MISS from these responses alone.

### 16.1. Vietnamese, Identity Encoding

**Linux/macOS:**

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:8100/catalog
```

Expected readable UTF-8 body:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
ETag: "catalog-vi-identity-v1"
Content-Type: application/json; charset=utf-8

{"language":"vi","title":"Catalog (VI)","version":1}
```

This illustrates key headers; the Java server may add `Date` and vary header casing or ordering. **`Content-Encoding` does not appear for the identity variant.**

### 16.2. English, Identity Encoding

```bash
curl -i \
  -H 'Accept-Language: en' \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:8100/catalog
```

Expected English body:

```http
Content-Language: en
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-en-identity-v1"

{"language":"en","title":"Catalog","version":1}
```

Same URI and content type, yet the selected representation differs due to request language. That is what `Vary: Accept-Language` enables HTTP caches to distinguish.

### 16.3. Vietnamese, Real Gzip Encoding

```bash
curl -i --compressed \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:8100/catalog
```

Expected response headers include:

```http
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-gzip-v1"
```

`--compressed` tells `curl` to decompress supported codings so the body prints cleanly. **On the wire, the lab transmits real gzip bytes**, differing from the identity variant. `Content-Length` reflects **post-compression bytes**, which can differ from the length of the decompressed JSON shown.

If sending `-H 'Accept-Encoding: gzip'` without decompression, never parse raw binary bytes as JSON text.

### 16.4. English, Gzip Encoding

```bash
curl -i --compressed \
  -H 'Accept-Language: en' \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:8100/catalog
```

Expect `ETag: "catalog-en-gzip-v1"` and the English body decompressed by `curl`. This is the **fourth variant**. Alternate across all four variants to observe ETags matching the exact selected representation of each request.

### 16.5. Omitting Language and Encoding

```bash
curl -i http://127.0.0.1:8100/catalog
```

The lab server defaults to `en` + `identity`, emitting ETag `"catalog-en-identity-v1"`. In a real HTTP cache, however, **a request omitting headers does not automatically Vary-match a request that sent `Accept-Language: en`/`Accept-Encoding: identity`** merely because the demo origin picked the same body. Always test both **absent** and **present** headers.

### 16.6. Testing `gzip;q=0`

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: gzip;q=0' \
  http://127.0.0.1:8100/catalog
```

The lab selects `identity`, because only the exact string `gzip` enables gzip. In real HTTP negotiation, `gzip;q=0` rejects gzip; this also shows why `contains("gzip")` is a **dangerous** parser. The demo does not support all valid `Accept-Encoding` header forms.

### 16.7. Revalidating with the Exact ETag of `vi+gzip`

```bash
curl -i --compressed \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: gzip' \
  -H 'If-None-Match: "catalog-vi-gzip-v1"' \
  http://127.0.0.1:8100/catalog
```

The origin returns `304 Not Modified` without a JSON body, carrying `Vary` and `ETag`. **This is not a `curl` cache HIT**; you passed the validator manually. A real HTTP cache needs a matching stored compressed body to reuse after successful validation.

### 16.8. Using the `vi+gzip` ETag with `en+gzip`

```bash
curl -i --compressed \
  -H 'Accept-Language: en' \
  -H 'Accept-Encoding: gzip' \
  -H 'If-None-Match: "catalog-vi-gzip-v1"' \
  http://127.0.0.1:8100/catalog
```

The origin selects the `en+gzip` representation with a different ETag, so the simple lab parser returns `200` with the `en` body and ETag `"catalog-en-gzip-v1"`. This demonstrates **variant-specific validation**, though not a full HTTP conditional parser.

### 16.9. Bumping Version to Change Representations and ETags

```bash
curl -i -X POST \
  http://127.0.0.1:8100/control/version-up

curl -i \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: identity' \
  -H 'If-None-Match: "catalog-vi-identity-v1"' \
  http://127.0.0.1:8100/catalog
```

If freshly started and bumped once, version becomes 2, and the request carrying v1 receives `200` with ETag `"catalog-vi-identity-v2"`. If bumped multiple times, read the actual version rather than assuming v2.

### 16.10. Testing Dynamic ACAO and `Vary: Origin`

```bash
curl -i -H 'Origin: https://app-a.example.test' \
  http://127.0.0.1:8100/cors

curl -i -H 'Origin: https://app-b.example.test' \
  http://127.0.0.1:8100/cors

curl -i -H 'Origin: https://untrusted.example.test' \
  http://127.0.0.1:8100/cors

curl -i http://127.0.0.1:8100/cors
```

| Request Origin | `Vary` | ACAO in Response |
| --- | --- | --- |
| App A allowlisted | `Origin` | `https://app-a.example.test` |
| App B allowlisted | `Origin` | `https://app-b.example.test` |
| Not allowlisted | `Origin` | No ACAO emitted |
| Missing `Origin` | `Origin` | No ACAO emitted |

**The JSON body stays unchanged**, yet CORS metadata varies. A caching proxy ignoring `Vary` can hand app A's ACAO to app B or to a request lacking `Origin`. Browser CORS outcomes depend on that metadata; `curl` alone does not enforce browser policy.

### 16.11. Fake-User Profiles and `no-store`

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8100/profile

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8100/profile

curl -i http://127.0.0.1:8100/profile
```

Expected: user A `200` JSON A, user B `200` JSON B, no bearer `401`. Every response carries `Cache-Control: no-store`. **HTTP caches must not store them**, with or without `Vary: Authorization`.

Use demo tokens only. Never store/copy real bearer tokens into command history, logs, or screenshots.

### 16.12. Windows PowerShell Equivalent Commands

```powershell
curl.exe -i -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8100/catalog"
curl.exe -i -H "Accept-Language: en" -H "Accept-Encoding: identity" "http://127.0.0.1:8100/catalog"
curl.exe -i --compressed -H "Accept-Language: vi" -H "Accept-Encoding: gzip" "http://127.0.0.1:8100/catalog"
curl.exe -i --compressed -H "Accept-Language: en" -H "Accept-Encoding: gzip" "http://127.0.0.1:8100/catalog"
curl.exe -i -H 'If-None-Match: "catalog-vi-identity-v1"' -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8100/catalog"
curl.exe -i -H "Origin: https://app-a.example.test" "http://127.0.0.1:8100/cors"
curl.exe -i -H "Origin: https://app-b.example.test" "http://127.0.0.1:8100/cors"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8100/profile"
```

PowerShell typically invokes `curl.exe` instead of the `curl` alias. Mock values do not represent production auth/CORS configurations.

### 16.13. Does `X-Lab-Origin-Requests` Prove a `Vary` Cache HIT?

No. `X-Lab-Origin-Requests` increments on **every request reaching the Java origin**. Calling directly increments the counter on each request. If a real caching proxy sits in front of the lab:

- A fresh HIT may send zero GETs to the origin.
- A cached response may **replay the old header count** from its stored entry.
- A `Vary` mismatch causes a semantically valid cache MISS and increments the counter.
- A CDN may normalize `Accept-Encoding`/`Accept-Language` per its own policy while still returning the right representation.
- A counter alone cannot prove a shared cache stored/reused properly.

To test end-to-end, examine **cache diagnostics + origin logs + request/response fields** together. Never treat low TTFB or an unchanged counter as sole standalone proof.

## 17. Java `HttpClient`: Same URI, Request Fields Pick Different Bodies

`java.net.http.HttpClient` (JDK 11+) lets you send varying request headers, read `Vary`/`ETag`/`Content-Encoding`, and perform conditional GETs. **It does not automatically become a standard persistent HTTP response cache** just by reusing an instance or connection.

### 17.1. Creating `VaryClient.java`

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.zip.GZIPInputStream;

public class VaryClient {
    private static final URI CATALOG =
            URI.create("http://127.0.0.1:8100/catalog");
    private static final URI CORS =
            URI.create("http://127.0.0.1:8100/cors");

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        getCatalog(client, "vi", "identity", null);
        getCatalog(client, "en", "identity", null);

        String viGzipEtag =
                getCatalog(client, "vi", "gzip", null);
        getCatalog(client, "en", "gzip", null);

        // Matching vi + gzip variant: lab returns 304.
        getCatalog(client, "vi", "gzip", viGzipEtag);

        // ETag for vi + gzip does not belong to en + gzip.
        getCatalog(client, "en", "gzip", viGzipEtag);

        getCors(client, "https://app-a.example.test");
        getCors(client, "https://app-b.example.test");
    }

    private static String getCatalog(
            HttpClient client, String language,
            String encoding, String condition)
            throws Exception {
        HttpRequest.Builder builder =
                HttpRequest.newBuilder(CATALOG)
                        .timeout(Duration.ofSeconds(5))
                        .header("Accept-Language", language)
                        .header("Accept-Encoding", encoding)
                        .GET();

        if (condition != null && !condition.isEmpty()) {
            builder.header("If-None-Match", condition);
        }

        HttpResponse<byte[]> response = client.send(
                builder.build(),
                HttpResponse.BodyHandlers.ofByteArray());

        String vary = response.headers()
                .firstValue("Vary").orElse("(none)");
        String etag = response.headers()
                .firstValue("ETag").orElse("");
        String contentEncoding = response.headers()
                .firstValue("Content-Encoding").orElse("identity");

        System.out.println(language + "/" + encoding +
                ": HTTP " + response.statusCode());
        System.out.println("  Vary=" + vary);
        System.out.println("  ETag=" + etag);
        System.out.println("  Content-Encoding=" + contentEncoding);

        if (response.statusCode() == 304) {
            System.out.println(
                    "  304: no new body; requires matching stored body");
        } else if (response.statusCode() == 200) {
            byte[] decoded = response.body();

            if ("gzip".equalsIgnoreCase(contentEncoding)) {
                try (GZIPInputStream gz = new GZIPInputStream(
                        new ByteArrayInputStream(decoded))) {
                    decoded = gz.readAllBytes();
                }
            }

            System.out.println("  Body=" +
                    new String(decoded, StandardCharsets.UTF_8));
        } else {
            System.out.println(
                    "  Unexpected status: " + response.statusCode());
        }

        return etag;
    }

    private static void getCors(
            HttpClient client, String origin)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(CORS)
                .timeout(Duration.ofSeconds(5))
                .header("Origin", origin)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Origin=" + origin +
                " status=" + response.statusCode());
        System.out.println("  Vary=" +
                response.headers().firstValue("Vary")
                        .orElse("(none)"));
        System.out.println("  ACAO=" +
                response.headers()
                        .firstValue("Access-Control-Allow-Origin")
                        .orElse("(absent)"));
    }
}
```

### 17.2. Running the Program

While `VaryLab` is running:

```bash
javac VaryClient.java
java VaryClient
```

Expect `200` with appropriate bodies on the first four requests. The fifth request (`vi+gzip` with its matching ETag) returns `304`; the sixth (`en+gzip` using the `vi+gzip` ETag) returns `200`. The two `/cors` calls receive distinct ACAO values for the two allowlisted Origins.

If the lab origin already bumped `VERSION` earlier, ETags will not end with `v1`; the client captures the `vi+gzip` variant's returned ETag at runtime. Thus the demo keeps working after version bumps.

### 17.3. Why Use `BodyHandlers.ofByteArray()`?

A `Content-Encoding: gzip` body consists of compressed bytes; the code reads `Content-Encoding` and decompresses via `GZIPInputStream` before printing JSON. **Never decode raw gzip bytes straight into `new String(...)`**, and never confuse decoded byte length with wire `Content-Length`.

If another HTTP client/library performs transparent decompression, check its handler semantics. With this JDK lab, we explicitly send/read the gzip representation and decode it in the example.

### 17.4. `304` Carries No Body in Java `HttpClient`

In the `304` branch, the code deliberately avoids parsing response bytes as JSON. A real cache wanting to reuse a body must hold the matching stored representation, matching `Vary`, and validator, then merge metadata per HTTP rules.

The program also does not cache `viGzipEtag` as a global/shared cache entry; it is just a string illustrating conditional GET. Never turn this snippet into a production HTTP cache.

### 17.5. The Program Does Not Enforce Browser CORS Policy

`HttpClient` is a Java HTTP client; it does not enforce browser `fetch` CORS restrictions. It can read the body and ACAO even when `Origin` is not allowlisted. `getCors` **only observes headers**, not full browser enforcement. Use Browser DevTools/JavaScript from allowed origins to test web-app behavior.

### 17.6. Components Still Missing for a Production HTTP Cache

A complete HTTP response cache must also:

1. Evaluate storage eligibility by method/status, `Cache-Control`, and `Authorization`.
2. Key primarily by method + target URI with appropriate context.
3. Store original request fields named by `Vary`, normalized per field semantics.
4. Handle absent fields, combined headers, case-insensitive field names, and `Vary: *`.
5. Pick the matching representation/validator across gzip, identity, languages, and CORS metadata.
6. Compute `Date`/`Age`, `max-age`/`s-maxage`/`Expires`, and freshness.
7. Support conditional GET/HEAD, `304` metadata updates, and `206` ranges properly.
8. Separate private/shared HTTP caches, security/session partitioning, and CORS interactions.
9. Handle concurrent store/evict/revalidate, variant caps, request collapsing, and quotas.
10. Prevent cache poisoning, cross-user/tenant leaks, and logging raw tokens.

**Never turn the Java snippet into a `Map<URI, byte[]>` shared cache**, as it would skip nearly every constraint that makes `Vary` essential.

## 18. Case Studies: Common Operational `Vary` Failures

### 18.1. CDN Returns Vietnamese for an English Request

Origin emits `Vary: Accept-Language` and separate `vi`/`en` bodies, yet the edge custom cache key hashes path only.

**Analysis:** Wrong variant matching; a cached `vi` response must never serve an `en` request. Fix the cache policy, purge mis-cached variants, and add alternating-language tests.

### 18.2. Client Rejecting Gzip Receives Compressed Bytes

Origin sets `Content-Encoding: gzip` and `Vary: Accept-Encoding`, yet a proxy drops the encoding dimension.

**Analysis:** Identity-only clients fail parsing JSON upon receiving gzip bytes. Fix negotiation/coding metadata, verify ETags/ranges, and test identity-only clients.

### 18.3. Origin Omits `Vary` Even Though Body Depends on Language

Server returns `vi`/`en` per `Accept-Language`, yet responses emit only `Cache-Control: public, max-age=600`.

**Analysis:** Shared caches may store one copy and serve it to every request under that primary key. Fix header generation at the origin **across every code branch** and purge entries cached prior to the fix.

### 18.4. `Vary: *` Paired with One-Day TTL

A team emits `Cache-Control: public, max-age=86400` and `Vary: *` because they "want safe caching."

**Analysis:** `Vary` matching always fails; HTTP caches cannot reuse stored responses normally. `Vary: *` is neither `no-store` nor an authorization control.

### 18.5. Default English Conflated with Explicit English

Stored request omitted `Accept-Language`, origin returned `en`; new request sends `Accept-Language: en`.

**Analysis:** Never assume absent and present match just because the origin currently defaults both to English. Follow HTTP matching/normalization semantics.

### 18.6. Lowercase `accept-language` Treated as a Different Header

An HTTP/2 request carries `accept-language: vi`; stored response lists `Vary: Accept-Language`.

**Analysis:** Field names are case-insensitive. Never split dimensions by casing; doing so is a parser/cache implementation bug.

### 18.7. Server Compresses `gzip;q=0` into Gzip

Server checks `contains("gzip")` to pick encoding instead of parsing q-values.

**Analysis:** `q=0` declares gzip unacceptable. That is a content negotiation bug even before caching; fix the parser, then verify `Vary`/encoding behavior.

### 18.8. CORS App B Receives App A's ACAO

API emits dynamic ACAO per `Origin`, yet a shared cache serves the cached header to another origin.

**Analysis:** Missing or dropped `Vary: Origin`/custom key. App B fails browser CORS even with HTTP `200`. Fix metadata selection and CDN policy.

### 18.9. Origin Echoes Any `Origin` with Credentials

Backend copies request `Origin` straight into ACAO and enables credentialed CORS without an allowlist.

**Analysis:** This is a CORS/security vulnerability that `Vary` cannot fix. Enforce a strict allowlist, credential controls, auth, and audit cache behavior.

### 18.10. `Vary: Cookie` Spawns Millions of Variants

A public landing page adds `Vary: Cookie` while cookies hold unique session and analytics values.

**Analysis:** Variant cardinality explodes, HITs plummet, and keys/logs risk exposing secrets. Decouple public bodies from personalized state and design safe locale/experiment buckets.

### 18.11. `Vary: Authorization` Used as an "Authorization Mechanism"

`GET /me` returns user-specific data with `Cache-Control: public, Vary: Authorization`.

**Analysis:** `Vary` never verifies tokens, revocations, or tenant scope. Prefer `private`/`no-store` by sensitivity plus authenticated access control; never enable shared caching lightly.

### 18.12. `private` Overridden by CDN Cache-Everything Rule

Origin returns `private, Vary: Accept-Language` for a profile, yet a custom CDN rule stores full responses anyway.

**Analysis:** Shared-cached responses risk leaking user data. Treat as a security incident: bypass/purge and fix vendor overrides. Accurate language `Vary` cannot fix broken `private` scoping.

### 18.13. CDN Strips Query String from Key

`/catalog?page=1` and `?page=2` collapse in a shared cache, despite complete language `Vary`.

**Analysis:** The primary key is broken, and `Vary` cannot rescue it. Queries belong to the target URI; ignore params only when contractually proven safe.

### 18.14. Vietnamese ETag Used to Revalidate English

A cache grabs `"catalog-vi-v2"` and sends `If-None-Match` for a selected `en` representation.

**Analysis:** The validator belongs to a different variant. Fix selection before sending conditional requests; `304` never authorizes serving the wrong stored body.

### 18.15. Gzip and Identity Reuse the Same Strong ETag

Origin shares one strong ETag across compressed and identity bodies without accounting for the selected representation.

**Analysis:** Strong validators must reflect byte-level representation identity per HTTP semantics. Audit coded representations, `Vary: Accept-Encoding`, `206`/`If-Range`, and metadata.

### 18.16. `206` Splices Byte Ranges from Two Content Codings

Cache receives `Range 0–999` from gzip and `Range 1000–1999` from identity, stitching them together as one file.

**Analysis:** Mismatched byte representations produce corrupted payloads. Enforce strict strong-validator/Range/content-coding rules and `Vary` matching.

### 18.17. Reverse Proxy Compresses Without Updating `Vary`

Origin emits identity JSON, and the proxy compresses for gzip-capable clients without updating headers.

**Analysis:** The intermediary created a new variant; it must maintain accurate downstream `Vary`/coding/cache keys/validators. Do not blame the origin when proxies perform the transform.

### 18.18. Backend Adds a Language Variant in a New Deploy

Older code returned one language without `Vary`; new code emits `vi`/`en` with `Vary: Accept-Language`.

**Analysis:** CDNs/browsers may still hold older stored entries during their freshness window. Plan rollout/invalidation/versioning and test against pre-existing cached objects.

### 18.19. Cached Vietnamese `404` Served to Everyone

Error handler localizes `404`, yet the cacheable response omits `Vary: Accept-Language`.

**Analysis:** Negative caching still has representation selection; Vietnamese errors can be served to English callers. Audit `404`/redirects/error pages alongside `200`.

### 18.20. English Redirect Sent to `/vi/start`

Origin selects `302 Location` by request language, yet the redirect response omits `Vary`.

**Analysis:** CDN may reuse the wrong redirect target. The redirect response and the destination request are separate exchanges; key, TTL, and `Vary` must all align.

### 18.21. HTTP/3 Request Gets Wrong Variant Due to Uppercase `Vary` Name

A team suspects `Vary: Accept-Language` fails to match lowercase `accept-language` in h3.

**Analysis:** Header field names are case-insensitive; wire framing never alters `Vary` semantics. Look for a parser/config bug, not a QUIC quirk.

### 18.22. Service Worker Serves Old Body Despite Accurate CDN `Vary`

Browser runs a service worker whose custom Cache API key uses URL only; app switches language yet SW serves `vi`.

**Analysis:** Likely an application-cache-layer bug, not HTTP cache/CDN. Inspect the response source and implement variant selection in the service worker if caching intentionally.

### 18.23. `Vary: X-Request-Id` Eliminates All HITs

Every request carries a unique ID; the origin emits identical public JSON yet varies by request ID.

**Analysis:** `X-Request-Id` does not change the representation and must not be in `Vary`. Avoid fragmenting caches with tracing headers.

### 18.24. Debugging CORS Preflight Using `GET` Cache Headers

Browser hits an `OPTIONS` preflight failure; the team checks `GET`'s `Cache-Control: max-age=600` and thinks preflight should be fresh.

**Analysis:** CORS-preflight caching follows its own semantics via `Access-Control-Max-Age`. HTTP GET caching and preflight are distinct; inspect the right method and hop.

### 18.25. High CDN HIT Rate, Yet Tenant A Sees Tenant B's Report

Custom key skips authenticated tenant identity and origin serves private data; `Vary: X-Tenant-Id` is present, yet the client supplies the header directly.

**Analysis:** Security incident. `Vary` never substitutes for trusted tenant identity or server authorization. Disable shared caching on the route, purge, investigate, and fix end-to-end access control.

### 18.26. Public Image Format Depends on `Accept`

Origin returns AVIF/WebP/JPEG based on `Accept` yet emits only `Vary: Accept-Encoding`.

**Analysis:** Wrong dimension: `Accept` negotiates media type/representation format, whereas `Accept-Encoding` negotiates content coding. Emit `Vary` matching selection logic or use distinct URLs per format.

### 18.27. `no-store` Response Still Carries `Vary: Origin`

Origin returns `Cache-Control: no-store` alongside `Vary: Origin` for dynamic ACAO.

**Analysis:** `no-store` already forbids HTTP caches from storing the response. `Vary` describes response variation without making it cacheable or stored. Security still relies on proper allowlists/authorization.

### 18.28. Low `Age`, Yet Wrong-Language Body

CDN serves `Age: 10`, `max-age=120`, and `vi` ETag for an `en` request.

**Analysis:** Entry is fresh by age yet failed variant selection. Fix `Vary` matching; freshness cannot excuse selecting the wrong variant.

### 18.29. `Vary: Accept-Language` Emitted Only on the English Branch

Origin's English branch emits `Vary`, while the Vietnamese branch forgot `Vary` in a separate code path.

**Analysis:** Depending on cache configuration, stored `vi` responses may be wrongly reused for `en`. Test every code branch and status after deployment, not just one happy path.

### 18.30. Raw Session Cookies Logged Inside Cache Keys

A CDN engineer adds `Cookie` into cache keys/logs to debug variants; monitoring inadvertently records session identifiers.

**Analysis:** Data protection failure even if responses hit the right user. Use opaque cache-variant IDs, redaction/hashing, and access-controlled logs; keep raw secrets out of telemetry.

## 19. Self-Check Questions and Answers

### Question 1. Is `Vary` a request header or a response header?

**Response header.** It lists request fields affecting the selected representation so HTTP caches check matching before reuse.

### Question 2. Does `Vary: Accept-Language` mean the origin must return Vietnamese?

**No.** It only states that representation selection depends on request `Accept-Language`. `Content-Language`/body reveals which representation was chosen.

### Question 3. Is `Vary: vi, gzip` valid?

**No.** `Vary` lists **request header names**, such as `Accept-Language` and `Accept-Encoding`, not values like `vi`/`gzip`.

### Question 4. Do identical URLs and `GET` always yield the exact same cached body?

**No.** One URI can have multiple variants via `Vary`, and caches must still check authentication, freshness, and `Cache-Control`.

### Question 5. How do the primary cache key and `Vary` differ?

The primary key normally includes method + target URI; `Vary` enables secondary matching against request fields tied to the selected representation.

### Question 6. Can a fresh `vi` entry satisfy an `en` request?

**No** if `Vary: Accept-Language` fails to match. TTL never legalizes a variant mismatch.

### Question 7. Does lowercase `accept-language` differ from `Accept-Language`?

**No.** HTTP field names are case-insensitive; lowercase h2/h3 names never alter `Vary` semantics.

### Question 8. Does a stored request lacking `Accept-Language` automatically match `Accept-Language: en`?

**Not by default.** Absent/present fields follow HTTP matching rules; never assume them equal arbitrarily.

### Question 9. Does `Vary: *` let a cache reuse stored responses normally?

**No.** `Vary` matching always fails for `*`.

### Question 10. Is `Vary: *` equivalent to `no-store`?

**No.** `Vary: *` prevents matching for reuse; `no-store` prohibits HTTP cache storage.

### Question 11. If `Vary` lists two request fields, can a cache ignore one if the other matches?

**No.** All listed fields must match according to the rules.

### Question 12. Does `Content-Encoding: gzip` prove the client sent `Accept-Encoding: gzip`?

**Not necessarily.** It describes the selected representation's coding; request negotiation and intermediary transforms both factor in. When encoding depends on the request, `Vary` generally reflects that dimension.

### Question 13. Can gzip bytes be returned to a client rejecting gzip on the same URI?

**No.** The cache must serve a representation/coding compatible with the request.

### Question 14. Does `gzip;q=0` mean gzip is preferred?

**No.** `q=0` marks the coding as not acceptable.

### Question 15. Do `Vary: Accept-Encoding` and `Vary: Accept-Language` do the same thing?

**No.** One selects content coding while the other selects language; if both affect the representation, `Vary` must list both.

### Question 16. When is `Vary: Origin` useful?

When response metadata such as `Access-Control-Allow-Origin` changes per request `Origin` and the response may be cached/reused.

### Question 17. What can happen if app A's ACAO gets cached for app B?

App B's browser requests may be blocked by CORS or receive wrong metadata; fix `Origin` variation/cache keys. CORS still never replaces auth.

### Question 18. Does `Access-Control-Allow-Origin: *` always require `Vary: Origin`?

**No**, if ACAO and the selected response are completely invariant with respect to `Origin`, varying on `Origin` may be unnecessary. With dynamic echoing/allowlists, handle variation properly.

### Question 19. Is CORS authorization for user A vs. user B?

**No.** CORS governs browser cross-origin access restrictions; backend authorization must independently verify user identity and permissions.

### Question 20. Does `Vary: Authorization` replace `private`/`no-store` on a user profile?

**No.** `Vary` only handles matching; it neither stops shared storage based on sensitivity nor verifies permissions.

### Question 21. Why can `Vary: Cookie` hurt performance?

`Cookie` headers carry diverse session/tracking values, multiplying variants, lowering hit ratios, and increasing key/metadata/logging risks.

### Question 22. Does `Set-Cookie` automatically forbid caching in every HTTP cache?

**No universal rule mandates that.** Vendor defaults differ; use explicit `Cache-Control` and security testing.

### Question 23. Does a `no-store` response rely on `Vary` matching for cache reuse?

No valid stored HTTP response exists to reuse. `no-store` prohibits HTTP cache storage; `Vary` never overrides it.

### Question 24. Can a `no-cache` response store a variant?

**Yes**, if eligible. However, it requires successful validation before reuse.

### Question 25. Does `ETag` replace `Vary`?

**No.** `ETag` is a representation validator, not a request-header selection rule.

### Question 26. Can a `304` for the `vi` variant revalidate the `en` body?

**No.** The cache must match the exact stored selected representation and validator.

### Question 27. Can gzip and identity casually share one strong ETag?

**No.** Strong validators must reflect byte-level representation identity per HTTP semantics; different coded bytes must be handled properly.

### Question 28. Does `Vary: Accept-Language` separate `/catalog?page=1` from `page=2`?

**No.** Target URI/query belong to the primary key; `Vary` never replaces the primary key.

### Question 29. Does HTTP/3 alter `Vary` semantics?

**No.** HTTP field/caching semantics stay consistent across HTTP/1.1, HTTP/2, and HTTP/3.

### Question 30. If `curl --compressed` prints clean JSON, did the server send identity bytes?

**No.** `curl` can decompress a gzip response automatically before printing. Check `Content-Encoding`/transfer bytes to tell.

### Question 31. Is `Vary: X-Request-Id` helpful for cache debugging?

Usually **no** if request ID does not alter the representation. It turns every request into a distinct variant, collapsing HITs.

### Question 32. What problem can `Vary: User-Agent` cause?

Raw `User-Agent` values have massive cardinality; unless representations genuinely vary by it, avoid adding that dimension.

### Question 33. If an origin updates `Vary` today, are old stored entries deleted?

**No.** Earlier stored entries may still retain old metadata; use versioning/purging/validation/rollout plans as needed.

### Question 34. Are browser local cache and service worker Cache API identical?

**No.** Service worker code can apply arbitrary caching rules. A wrong-language body might come from SW rather than the CDN/HTTP cache.

### Question 35. Does fresh `Age: 10` guarantee the cache chose the right variant?

**No.** Freshness and `Vary` selection are two separate checks.

### Question 36. If the CDN reports HIT while user B receives profile A, is that a success?

**No.** That is potentially a **cross-user cache leak security incident**. Prioritize bypass/purge and audit identity/cache keys/authorization.

## 20. Design, Deployment, and Incident Response Checklists

### 20.1. Before Emitting `Vary`

1. **Representation selection:** Which request headers truly alter the origin's body/metadata?
2. **Names:** Does `Vary` contain **field names** only, never values?
3. **Coverage:** Do all code branches, languages, error paths, and redirects emit `Vary` consistently?
4. **Absence:** Which representation does a request without the header receive?
5. **Content negotiation:** Are `Accept`/`Accept-Language`/`Accept-Encoding`/Client Hints parsed per field semantics?
6. **Encoding:** Does `Content-Encoding` match transmitted bytes, with valid strong ETags separating gzip/identity?
7. **CORS:** Does dynamic `Origin`-based ACAO pair `Vary: Origin` with a strict allowlist?
8. **Identity:** Do requests carry `Authorization`/`Cookie` or tenant scopes?
9. **Policy:** Is the response genuinely public-safe, or does it need `private`/`no-store`?
10. **Key:** Are target URI, query, host/scheme, and custom CDN keys accurate?
11. **Validators:** Do `ETag`/`Last-Modified` distinguish selected representations where needed?
12. **Freshness:** Are `Cache-Control`, `Age`, `Date`, `Expires`, and revalidation enforced after variant matching?
13. **Variants:** Does combination count fit storage and HIT-rate budgets?
14. **Rollout:** Do older stored entries need purging/versioning when negotiation rules change?
15. **Tests:** Have you tested present/absent headers, values, languages, codings, browser/CDN layers, and multiple identities?

### 20.2. When Deploying or Configuring a CDN

1. Verify the actual **primary key**: method/URI/scheme/host/query.
2. Confirm the CDN respects `Vary` or equivalent config; never drop dimensions affecting representations.
3. Avoid path-only custom keys for resources with query/authority variations.
4. Never normalize `Accept-Language`, `Accept-Encoding`, or `Origin` via faulty substring rules.
5. Distinguish case-insensitive header names from field-specific value casing/semantics.
6. Test `Vary: *`: ensure stored responses are never served as regular variant HITs.
7. Verify multi-tier origin shield/edge setups; the entire chain must enforce matching/scope.
8. Check CDN compression/transforms and corresponding `Vary`/ETag/`Content-Encoding` updates.
9. Verify `304` metadata merges never turn variant A into variant B.
10. Never shared-cache personalized responses relying solely on `Vary` over cookies/tokens.
11. Keep raw `Cookie`/`Authorization`/PII out of cache-key logs/analytics.
12. Monitor per-variant HIT, MISS, evictions, normalizations, and origin bytes.
13. Maintain a purge/rollback plan whenever the `Vary` contract changes.
14. Test statuses `200`, `206`, `301`/`302`/`308`, `404`, and error payloads where relevant.
15. On any cross-user leak, **disable shared caching immediately**, never delaying for hit ratio.

### 20.3. Minimum Regression Matrix

| Test | Request A | Request B | Passing Criterion |
| --- | --- | --- | --- |
| Language | `vi` | `en` | Never serve `vi` body to `en` |
| Encoding | `gzip` | `identity` | Never send gzip bytes to `identity` |
| Two fields | `vi+gzip` | `en+gzip` | `Vary` match fails |
| Two fields | `vi+gzip` | `vi+identity` | `Vary` match fails |
| Absent/present | Missing `Accept-Language` | `Accept-Language: en` | Do not assume match by default |
| Header names | `accept-language` | `Accept-Language` | Names case-insensitive |
| Wildcard | Response `Vary: *` | Request matching URI | No regular reuse |
| CORS | App A `Origin` | App B `Origin` | Distinct accurate ACAO per `Origin` |
| CORS unknown | Untrusted `Origin` | Allowlisted app | Never emit another app's ACAO |
| No Origin | Absent | App A `Origin` | Do not assume match when varying on `Origin` |
| Auth | `Bearer demo-a` | `demo-b` | Zero shared-cache profile reuse |
| Tenant | `tenant A` | `tenant B` | Zero cross-user/tenant reuse |
| Cache Control | `no-store` response | Repeated GET | Zero stored HTTP HITs |
| Revalidation | `vi` ETag | `GET en` | Never use `304` to return `vi` for `en` |
| Encoding ETag | Strong ETag gzip | `identity` | Validators match coded bytes |
| Query | `page=1` | `page=2` | Never collapse distinct resources |
| Redirect | Language `vi` | Language `en` | `Location` matches variant |
| Error | Localized `404 vi` | `404 en` | Never mix error bodies |
| Deployment | Old `Vary` | New `Vary` | Proper invalidation/metadata |
| HTTP versions | HTTP/1.1 | HTTP/3 | Unchanged semantics |

### 20.4. When Users Receive the Wrong Representation

1. **Identify the responding layer:** browser cache, service worker, CDN edge, shield, proxy, or origin?
2. **Capture the full request:** method, scheme/authority/path/query, language/encoding/`Origin`, redacted credentials context.
3. **Read stored response metadata:** `Vary`, `Content-Language`, `Content-Encoding`, ACAO, `ETag`, and `Cache-Control`.
4. **Compare against the request that produced the stored entry** across all dimensions named in `Vary`.
5. **Inspect raw vs. normalized cache keys** and per-hop policies, not just the vendor dashboard.
6. **Separate freshness from matching:** valid `Age`/TTL does not guarantee the right variant.
7. **Check revalidation:** did a `304` match the exact selected representation?
8. **Check compression/transforms:** did a proxy modify bytes without updating `Vary`/`ETag`?
9. **Check deploys/purges:** did stale entries remain from before the origin started emitting the updated `Vary`?
10. **If PII/tenant mismatch occurred:** bypass/purge and run an incident review rather than merely patching UI locale.
11. **Add multi-user/tenant and multi-origin browser tests**, not just a single happy-path call.
12. **Re-measure:** variant correctness, auth isolation, HIT/MISS, and error rates; never boost speed by removing required `Vary` headers.

### 20.5. Strategy Selection Decision Table

| Need | Preferred Direction | Caution |
| --- | --- | --- |
| Public content by language | `Vary: Accept-Language` or distinct language URLs | Test absent/default and q-values |
| Public gzip/identity | `Vary: Accept-Encoding` + accurate `Content-Encoding` | Keep validators and bytes aligned |
| Dynamic ACAO per `Origin` | `Vary: Origin` + allowlist | CORS is not authorization |
| Content per bearer token | `private` or `no-store` | `Vary: Authorization` is insufficient |
| Highly sensitive profile | `no-store` | Does not remove logs/app state |
| Public format via `Accept` | `Vary: Accept` or separate URLs | Never confuse `Accept` with `Accept-Encoding` |
| Multi-value A/B buckets | Stable URL/bucket strategy, proper key | Avoid raw `Cookie` cardinality |
| URI whose selection cannot be field-listed | `Vary: *` when those exact semantics are needed | Prevents normal reuse |
| Many clients, same public JSON | Omit pointless `Vary` dimensions | Excess `Vary` crushes HIT rate |
| Wrong old cached variants lingering | Purge/invalidate/versioning | Origin fixes do not wipe cached entries |

## 21. Summary: Only a Matching Request May Reuse a Matching Representation

**`Vary` answers one very specific question:** when an HTTP cache already holds a stored response, **does the incoming request match the request header fields that governed selection of that representation?** If not, the old variant's body/metadata must never be reused solely because method, URL, or TTL match.

The same `GET /catalog` can produce four variants:

```text
Accept-Language=vi, Accept-Encoding=gzip     → vi + gzip
Accept-Language=vi, Accept-Encoding=identity → vi + identity
Accept-Language=en, Accept-Encoding=gzip     → en + gzip
Accept-Language=en, Accept-Encoding=identity → en + identity
```

Response `Vary: Accept-Language, Accept-Encoding` tells caches to compare **both request fields**. `Content-Language`/`Content-Encoding` describe the returned representation; `ETag` enables revalidation of the **exact selected representation**. `Age`/`max-age` confirm whether the entry remains fresh, yet **freshness never turns the wrong variant into the right variant**.

Principles never to forget:

- **`Vary` is a response header listing *names* of request fields**, not values like `vi`/`gzip` or tokens.
- **Primary cache key** normally holds method + target URI; `Vary` performs **secondary matching** and never replaces URI/query/host.
- **Header names are case-insensitive**, whereas values carry distinct semantics; never normalize arbitrarily.
- **An absent request field** does not automatically equal a request field carrying the default value.
- **`Vary: *` disables regular `Vary`-matched reuse**, yet does not equal `no-store`.
- **`Accept-Language`** can select localized bodies; **`Accept-Encoding`** can select gzip/identity bytes; **`Origin`** can select CORS metadata.
- **`Vary: Authorization`/`Vary: Cookie` is neither authentication nor authorization**, and can worsen cardinality/metadata security.
- **`private`/`no-store` govern storage scope**; `Vary` never overrides storage prohibitions.
- **`ETag`/`304` must match the selected representation**; an origin `304` carries no content to conjure a new body out of thin air.
- **Reverse proxies/CDNs can create variants via transforms**, so they must maintain accurate metadata, codings, keys, and validators.
- **Service workers, browser HTTP caches, and CDN shared caches** can cause distinct failure modes across layers.
- **HTTP/1.1, HTTP/2, and HTTP/3 preserve `Vary` semantics**; fast transport does not prove accurate cache matching.
- **Wrong `Vary` on public content breaks rendering; wrong cache isolation on user data leaks private info.**
- **Lifting HIT ratio by dropping a necessary `Vary` dimension trades correctness for speed**, which is never a valid optimization.

When inspecting any cached response, check in order:

1. **Is storage permitted?** Method/status, `Cache-Control`, credentials, and data classification.
2. **Is it the right resource?** Method + full target URI and trusted cache partitioning.
3. **Is it the right variant?** `Vary` fields, stored request values, absent/present checks, and valid normalizations.
4. **Is reuse allowed right now?** `Date`/`Age`/`Expires`/freshness, request directives, and revalidation.
5. **Is it going to the right recipient?** Authenticated identity, tenant scope, CORS/browser context, and logs.

**Picking the right representation before checking whether it is fresh** is the core principle. Only when `Vary` matching, freshness/revalidation, and authorization boundaries all hold together can Java services, browsers, and HTTP intermediaries leverage caching for speed without breaking request–response communication or leaking data across requests.
