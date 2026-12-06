# Vary and the Relationship Between Content Negotiation and Cache Keys

## Lesson Objectives

After this lesson, you will be able to:

1. Explain why the same **URI** can produce different responses when the server negotiates via `Accept`, `Accept-Language`, or `Accept-Encoding`.
2. Distinguish the **primary cache key** based on method and target URI from the **selection conditions for stored responses** declared by `Vary`.
3. Read `Vary` accurately: a list of **request header names** (not selected values), how caches match old/new requests, and the special meaning of `Vary: *`.
4. Analyze cache hits/misses when clients change media type, language, or decompression capabilities.
5. Understand how `Vary` works together with `Cache-Control`, `ETag`, `304 Not Modified`, and intermediate caches like CDNs/reverse proxies.
6. Detect cache bugs that return the wrong JSON/HTML, translation, or content coding; avoid using `Vary` as a privacy protection mechanism.
7. Design practice scenarios and read request–response pairs properly to verify cache behavior per HTTP.

This lesson belongs to the **Content Negotiation** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. The module examines the entire HTTP request–response journey across URL, method, status code, headers, body, protocol version, connection, and caching. Here, the crucial link is: **the server selects a representation based on request headers; caches must know which request headers can cause the response to change**.

> **Main point:** `Vary` helps caches distinguish *variants* served for the **same resource**. It adds request-matching conditions for **reusing a stored response**; by itself it does not decide whether a response may be stored or is still fresh.

---

## 1. The Problem: Same URL Returning JSON or HTML

Suppose a lesson resource is identified by:

```text
https://learn.example.test/lessons/42
```

The server has two representations:

| Client Requests | Possible Success Response |
| --- | --- |
| `Accept: application/json` | `Content-Type: application/json` and JSON body |
| `Accept: text/html` | `Content-Type: text/html` and HTML body |

Both requests share the same `GET` method, same URI, and same logical resource. However, the **selected body and metadata** can differ.

Consider a cache sitting between client and server:

```mermaid
sequenceDiagram
    participant A as Client A (JSON)
    participant K as Shared Cache
    participant S as Origin Server
    participant B as Client B (HTML)
    A->>K: GET /lessons/42 + Accept: application/json
    K->>S: Cache miss, forward request
    S-->>K: 200 JSON + Vary: Accept
    K-->>A: JSON
    B->>K: GET /lessons/42 + Accept: text/html
    Note over K: Must match Vary: Accept
    K->>S: Do not reuse JSON version
    S-->>K: 200 HTML + Vary: Accept
    K-->>B: HTML
```

If the cache only looks at `GET` and the URI while ignoring the factor the server used to choose the representation, B risks receiving **JSON instead of HTML**. B might render incorrectly, parse data incorrectly, or hit format errors.

The solution is for the server to declare **`Vary: Accept`** in responses whose representation selection depends on `Accept`. From that, the cache knows requests must be compared on `Accept` before serving a stored response to another caller.

## 2. Primary Cache Key and Secondary Conditions via `Vary`

When deciding whether to reuse a stored response, an HTTP cache usually starts from the **method** and **target URI** (*primary cache key*). For matching stored responses, `Vary` supplies additional **request headers** that must be compared between the request that produced the stored response and the incoming request.

A conceptual model:

```text
Primary key:
    request method + target URI

Candidates with the same primary key:
    stored HTTP responses

For each candidate response:
    read that stored response's Vary field
    compare listed request headers:
        original request that produced the response
        current incoming request

Only a matching, reusable, fresh/validated response
may be served from cache.
```

This model helps understand the mechanism, **not a mandatory storage key format for every CDN or cache library**. An implementation may normalize requests, organize its own index, or store multiple representations under the same primary key.

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Primary key** | Which requests target the same resource/method to look up stored responses? | `GET https://learn.example.test/lessons/42` |
| **`Vary` / secondary selection condition** | Which request headers must match before reusing a response? | `Accept`, `Accept-Language` |
| **Freshness** | Can the stored response still be reused without revalidation? | `Cache-Control: max-age=300` |
| **Storability/reusability** | Does policy allow the cache to store and reuse it? | `Cache-Control: public`, `private`, `no-store` |
| **Revalidation** | Does the stored response still match resource state? | `ETag`, `If-None-Match`, `304` |

Saying "`Vary` adds fields to the cache key" is a convenient shorthand, but remember the actual standard rule: **caches use the `Vary` info in a stored response to compare the request that created that response with the current request**. `Vary` only names **the field names**, not a value pinned by the server into the response.

## 3. `Vary` Syntax and How to Read It

`Vary` is a **response header**. Its value is normally a comma-separated list of request header names:

```http
Vary: Accept
```

```http
Vary: Accept-Language
```

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Header names are case-insensitive; `accept-language` and `Accept-Language` refer to the same field name in HTTP. Title-casing is only a formatting convention.

**Do not write client values into `Vary`.** The following example misstates the purpose of `Vary`:

```http
Vary: Accept: application/json
```

`Vary` expects the **field name** `Accept`, not the string `Accept: application/json`. The value `application/json` resides in the **request** that produced the response and is recorded by the cache for matching.

### When Multiple Factors Determine the Representation

A server may negotiate simultaneously:

| Influential Request Header | Response Header Describing Chosen Representation | `Vary` Example |
| --- | --- | --- |
| `Accept` | `Content-Type` | `Vary: Accept` |
| `Accept-Language` | `Content-Language` | `Vary: Accept-Language` |
| `Accept-Encoding` | `Content-Encoding` (when compressed) | `Vary: Accept-Encoding` |
| All three headers | All three corresponding metadata groups | `Vary: Accept, Accept-Language, Accept-Encoding` |

Key point: **`Content-Type`, `Content-Language`, and `Content-Encoding` describe the selected response**; whereas **`Vary` describes the inputs to the response-selection process that caches must pay attention to**.

### Must a Header in `Vary` Always Be Present in the Request?

No. If a response was chosen based on whether the request **had or lacked** `Accept-Language`, that field name can still appear in `Vary`.

When matching, a cache must properly handle an **absent** field in both the original request and current request. Where appropriate, a cache may normalize field values semantically, such as normalizing whitespace, combining header lines, or item ordering when comparison permits. Do not assume every cache performs naive byte-for-byte header comparison, nor assume two differently ordered lists are always equivalent.

## 4. Walkthrough of Cache Hit/Miss Under `Vary: Accept`

Suppose the server has JSON and HTML, and responses may be cached for 5 minutes. Client A:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
```

Server chooses JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

The cache stores the response along with details of request A, including `Accept: application/json`.

Later, client B sends:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
```

If the response is still **fresh** and meets cache rules and other conditions, the cache **can reuse** the JSON version because request B satisfies the `Vary: Accept` condition. This case is a **cache hit** capable of being served directly without calling origin.

Client C sends:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
```

The cache checks the stored JSON version: `Accept` in request C **does not match** the corresponding `Accept` from request A in selection semantics. Therefore the cache **must not use that JSON version to reply to C**. The cache may look for another stored HTML version; if none exists, it forwards the request to origin.

Suppose origin returns HTML:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=300
Vary: Accept

<!doctype html>
<html lang="vi">
  <body><h1>Hành trình HTTP</h1></body>
</html>
```

Now the cache can keep both JSON and HTML responses under the same method/URI, each associated with its corresponding request header values. Storage organization depends on implementation, yet the outcome must be right: a request wanting JSON must not mistakenly get HTML, and vice versa.

### Important Rules

- **Matching `Vary` is not enough to use the cache:** freshness, cache directives, request/response conditions, and validation state must also be checked.
- **Not matching `Vary` does not always require contacting origin:** another suitable stored response might exist.
- **`Vary` does not require origin to return the same body for every request with identical header values:** resources can still change over time, access rights, and other factors.
- **A request with multiple choices in `Accept`** can differ from a JSON-only request even though both receive JSON; caches follow HTTP matching rules rather than naively assuming two requests match just because the server picked JSON last time.

## 5. `Vary: Accept-Language`: Preventing Caches from Returning the Wrong Language

Suppose resource `/lessons/42` has Vietnamese and English versions, both served at the same URI. Client A:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: vi, en;q=0.5
```

Server chooses the Vietnamese version:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=600
Vary: Accept-Language

<html lang="vi"><body><h1>Bài học HTTP</h1></body></html>
```

Client B wants English instead:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: en, vi;q=0.5
```

The cache must recognize that **`Accept-Language` changed**, so it must not reuse the Vietnamese version based solely on URI. Origin can return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Cache-Control: public, max-age=600
Vary: Accept-Language

<html lang="en"><body><h1>HTTP lesson</h1></body></html>
```

If the server **omits** `Vary: Accept-Language` even though it uses that header to pick language, the cache can reuse the wrong variant. If the response is in a shared cache, users receive content in the wrong language despite a valid request.

**Note on fallback:** `Accept-Language` only states preference. A server may return a default language when translations are missing per API contract. `Content-Language` must describe the actual language, while `Vary` must reflect the request header that affected translation selection; the two responsibilities do not replace each other.

### Should Every Language Be Added to `Vary`?

No. `Vary` contains the **header name** `Accept-Language` once, **not `vi`, `en`, or `q` values**. The specific language list belongs to the original request and is used by the cache for matching.

Also, not every multilingual system needs `Vary: Accept-Language`. If URIs already fix language, such as `/vi/lessons/42` and `/en/lessons/42`, where the server always returns the URI's language and **does not use `Accept-Language` to change responses at that URI**, then `Vary: Accept-Language` itself is usually unnecessary.

## 6. `Vary: Accept-Encoding` and Compressed Variants

A JSON response can be sent:

- Uncompressed (`identity`), usually **without `Content-Encoding`**.
- Compressed with `gzip`, response having `Content-Encoding: gzip`.
- Compressed with `br`, response having `Content-Encoding: br`.

Same `Content-Type: application/json`, yet **body bytes** differ. If a cache returns a gzip body to a client unable to decode gzip, the client may fail.

Client A supports gzip:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: gzip
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept-Encoding

[body is gzip-compressed JSON bytes]
```

Client B explicitly requests an uncompressed representation:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: identity
```

The cache cannot serve the stored gzip variant to B because `Accept-Encoding` does not match. Origin can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept-Encoding

{"id":42,"title":"Hành trình HTTP"}
```

**Even an uncompressed response needs `Vary: Accept-Encoding` if the server uses this request header to choose between compressed and uncompressed versions.** `Vary` depends on the selection mechanism, not on whether the current response carries `Content-Encoding`.

Do not confuse `Accept-Encoding: gzip` with "mandatory gzip": `identity` usually remains accepted unless explicitly excluded. And an **absent `Accept-Encoding` header** under HTTP semantics does not mean "only accepts `identity`." In examples testing an uncompressed-only case, using `Accept-Encoding: identity` is a clearer way to express it.

## 7. Multiple Negotiation Dimensions and Variant Set Size

Suppose an endpoint has:

- **2 media types:** JSON and HTML.
- **3 languages:** Vietnamese, English, Japanese.
- **2 body delivery forms:** uncompressed and gzip.

If all combinations exist, theoretically there could be:

```text
2 media types × 3 languages × 2 content codings
= 12 representation variants
```

If the server selects based on all three request headers, the response can declare:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language, Accept-Encoding

[gzip-compressed Vietnamese HTML body]
```

Caches must inspect **all three fields** in the request before reusing the response. If one field changes, the request may no longer match the stored response; comparison must follow HTTP's mechanism rather than picking along just one convenient dimension.

### Why Can Many Header Values Reduce Cache Hit Rates?

Browser A might send:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

Browser B might send:

```http
Accept-Language: vi, en;q=0.7
```

Both might receive the Vietnamese version from the server, yet **the request header values differ**. A `Vary`-compliant cache may have to treat them as non-matching requests when selecting a stored response, unless there is a semantically valid normalization mechanism.

Therefore, including too many needlessly varying fields in `Vary` can lower cache hit ratios. However, **you must not omit a needed `Vary` just to raise cache hits**: doing so risks returning the wrong representation.

### Some Effective Design Approaches

- Use **explicit URIs** for language or format when the product needs stable, shareable links.
- Only negotiate dimensions the server **actually supports**.
- Set `Vary` accurately to inputs determining variants; do not blindly add all request headers.
- At CDNs/reverse proxies, consider header normalization or cache key mechanisms **according to that system's own documentation**, while ensuring client preferences and capabilities are not distorted.
- Measure cache hits/misses and inspect actual responses rather than merely reading configuration.

Specific techniques can differ across servers, frameworks, caches, and CDNs. HTTP provides semantic rules; storage optimization is an implementation decision.

## 8. `Vary` Does Not Replace `Cache-Control`

A common conceptual mistake is: "With `Vary`, the response will be cached properly and always reused." In fact:

- `Vary` governs **matching conditions** against stored responses.
- `Cache-Control` and other cache rules govern **storability, reusability, and freshness**.
- When a response becomes stale, the cache may need to **revalidate** with origin even if `Vary` matches.

Example response permitted to be stored and fresh for a period:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

If this response is cached properly, the cache can reuse it while fresh **and** `Accept` matches.

Conversely:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Accept

{"id":42,"title":"Dữ liệu không lưu trữ"}
```

`no-store` instructs caches **not to store** the response under the corresponding rules. `Vary` does not disable `no-store` and does not make the response cacheable.

Comparison:

| Directive / Header | Cache-Related Effect |
| --- | --- |
| `Cache-Control: max-age=300` | Allows treating the response as fresh for up to 300 seconds per freshness rules |
| `Cache-Control: public` | Allows shared caches to store the response in appropriate cases, including some normally restricted responses |
| `Cache-Control: private` | Shared caches must not store the response as a shared response; private caches may store per other rules |
| `Cache-Control: no-store` | Caches must not store the response per directive |
| `Cache-Control: no-cache` | May store, but must revalidate before reuse |
| `Vary: Accept` | Only reuse response when request matches on `Accept` and satisfies other cache conditions |

**`no-cache` is not synonymous with `no-store`.** A response with `no-cache` can still be stored, yet the cache must revalidate before using it.

## 9. `Vary` Is Not a Security Barrier for Private Data

Suppose a response depends on the **logged-in account**, a cookie, or a token. Simply writing:

```http
Vary: Cookie
```

is not enough to guarantee user data can be stored safely in a **shared cache**. Rules for requests carrying `Authorization`, storability of personalized responses, and CDN configurations must be evaluated separately.

A response containing sensitive data may need a policy like:

```http
Cache-Control: private
```

or:

```http
Cache-Control: no-store
```

depending on purpose and data protection requirements. If personalized by session, improper public caching can serve one person's data to another; `Vary` should not be used in place of authorization, security controls, or proper shared-cache configuration.

### Is Language Selected from Cookie or `Accept-Language`?

If the server uses **cookie `locale=vi`** to pick a translation, yet returns:

```http
Vary: Accept-Language
```

the cache can still pick wrongly because the **request header that actually influenced the response is Cookie**, not `Accept-Language`. You must redesign the cache policy properly: perhaps separate URIs per language, use private caching, or an officially supported CDN keying method.

General principle: **`Vary` must reflect the actual inputs participating in response selection**. Yet that **does not mean** merely listing a personalized header makes a response safe for public sharing.

## 10. `Vary: *`: The Special Case

Besides a list of header names, `Vary` can take a special form:

```http
Vary: *
```

`*` here is **unlike** the wildcard in `Accept: */*` or `Accept-Encoding: *`.

Meaning of `Vary: *`: the factors that affected representation selection **cannot be fully determined by a cache through merely comparing a listed set of request headers**. Under HTTP caching rules, a response stored with `Vary: *` **always fails matching** for reuse on a new request.

| Header | Meaning |
| --- | --- |
| `Vary: Accept` | Compare `Accept` request header |
| `Vary: Accept, Accept-Language` | Compare both request headers |
| `Vary: *` | No request can match `Vary` to reuse the stored response |

Therefore, `Vary: *` reduces or eliminates the ability to reuse responses from cache under normal mechanisms. It is **not a good option to "cache every variant."** If a server wants to optimize CDNs for multiple variants, explicitly identify manageable request headers/URIs or cache key strategies instead of reflexively setting `Vary: *`.

Do not interpret `Vary: *` as `Cache-Control: no-store`: the two fields have **different semantics**. One speaks about matching capability upon reuse, the other speaks about storage.

## 11. `ETag`, `304 Not Modified`, and Revalidating Per Variant

`Vary` also matters when a response **has expired past freshness** and the cache wants to perform *revalidation* with origin.

Suppose origin has two versions:

- JSON, strong `ETag: "lesson42-json-v7"`.
- HTML, strong `ETag: "lesson42-html-v7"`.

Server returns JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept
ETag: "lesson42-json-v7"

{"id":42,"title":"HTTP"}
```

After the response becomes stale, the cache can send a **conditional request** for the JSON variant:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
If-None-Match: "lesson42-json-v7"
```

If the JSON representation still meets the `If-None-Match` condition, origin can return:

```http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=60
Vary: Accept
ETag: "lesson42-json-v7"
```

The `304` response **has no representation body**. The cache merges appropriate metadata from `304` with the stored response per HTTP rules, and can then reuse the still-valid JSON body. `Vary` remains crucial: revalidating the JSON variant **does not mean** the cache is allowed to serve the JSON body for an `Accept: text/html` request.

### `ETag` When Bodies Have Different Bytes

JSON and HTML are two representations with different bytes; hence **the same strong ETag should not be used** for both variants. Similarly, uncompressed JSON and gzip JSON bodies usually need distinct strong validators if representation data differs.

A **weak ETag** (e.g., `W/"lesson42-v7"`) has weak comparison semantics and can fit when two representations are considered semantically equivalent. Yet a weak validator does not replace the `Vary` matching requirement, and its usage depends on conditional/range requests.

Do not treat `ETag` as a media type selector key: **`ETag` validates a stored representation**, whereas **`Vary` determines which requests may reuse that representation**.

## 12. `Vary` at Origin, Reverse Proxy, and CDN

In a multi-tier architecture:

```mermaid
flowchart LR
    C[Client] --> B[Browser Cache]
    B --> D[CDN or Reverse Proxy]
    D --> O[Origin Server]
    O --> D
    D --> B
    B --> C
```

Every compliant HTTP cache tier can store responses and use `Vary` for matching. However, real-world CDNs also have their own **cache key/config**, which may normalize or ignore certain headers by configuration; verify actual behavior on the real path.

For example, origin sends:

```http
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language, Accept-Encoding
```

Yet if the CDN is configured to key solely by URL and deliberately ignores `Accept-Language`, it can serve the wrong language. When discovered, check:

1. Does origin **emit the right `Vary`** for headers it uses to pick variants?
2. Does the proxy/CDN **forward the request headers** origin needs?
3. Does the cache policy at each tier **respect `Vary`** upon reuse?
4. Is there **content transformation** (compression, translation, normalization) at the CDN, and does metadata stay accurate afterward?
5. Do custom cache key mechanisms cleanly separate the variants the application actually returns?

A reverse proxy can compress bodies itself. If it turns an uncompressed JSON body into gzip, metadata like `Content-Encoding`, `Content-Length`, `ETag` (if present), and `Vary` must align with the actual final response reaching the client.

**The reliable way to test** is observing both origin and client through the proxy/CDN, rather than merely reading origin configuration source code.

## 13. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Server returns JSON/HTML by `Accept` but omits `Vary: Accept` | Cache may return wrong media type | Declare `Vary: Accept` on responses depending on that header |
| Server returns `vi`/`en` by `Accept-Language` but omits `Vary` | Users receive wrong language | Add `Vary: Accept-Language` or use language-scoped URIs |
| Only adding `Vary: Accept-Encoding` when body has gzip | Uncompressed variant may be reused wrongly | Declare consistently based on **selection criteria** |
| Writing `Vary: application/json` | Invalid syntax/meaning because that is a media type value | Write field name: `Vary: Accept` |
| Adding many headers that do not affect the response | Cache hits drop, stored data fragments | Only list request headers that actually affect selection |
| Assuming `Vary` makes a response cacheable by itself | Ignores `Cache-Control` and freshness | Separate storage conditions from reuse conditions |
| Using `Vary: Cookie` to protect account data in a shared cache | Risk of data leakage if cache policy is wrong | Use private/no-store policies and safe configuration |
| Using `Vary: *` to "cache all versions" | Responses can never match again for cache reuse | Use a list of appropriate header names if determinable |
| Using the same strong `ETag` for byte-different JSON and HTML bodies | Semantically wrong variant validation | Use strong validators tailored to each representation |
| Cache returns an inappropriate `406` to another client | Valid requests may get wrong errors | Check cacheability and `Vary` of error responses per policy |
| Selecting language from cookie while only setting `Vary: Accept-Language` | Cache compares the wrong input | Align representation selection logic and cache policy |
| Checking only `Age` to conclude hit/miss | Can misread cache status | Cross-check origin/proxy logs and final response |

### Do Error Responses Need `Vary`?

Suppose a server has JSON but not XML; an `Accept: application/xml` request receives `406 Not Acceptable`, while `Accept: application/json` can receive `200 OK`.

If error responses **are stored and reused**, the cache must distinguish those two situations. When selecting responses by `Accept`, the server needs to evaluate `Vary: Accept` and suitable cache policy. A simple option for error responses depending on the application is:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{"title":"Not Acceptable","status":406}
```

`Cache-Control: no-store` in the example is not a mandatory requirement for all `406` responses; it illustrates a policy not to store this error response.

## 14. Practical Reading and Testing Workflow

### 14.1. Using `curl` to Observe Variants

The following commands **assume you deployed** an API at `http://localhost:8080/lessons/42` with JSON/HTML and Vietnamese/English. You cannot assume a real cache exists just because the server runs locally; to test cache hits/misses you must **enable browser/reverse proxy/CDN caching or a suitable HTTP cache**.

Request JSON:

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

Request HTML at the same URI:

```bash
curl -i \
  -H 'Accept: text/html' \
  http://localhost:8080/lessons/42
```

Request two languages:

```bash
curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: vi' \
  http://localhost:8080/lessons/42

curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: en' \
  http://localhost:8080/lessons/42
```

Request gzip then uncompressed:

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons/42

curl -i \
  -H 'Accept-Encoding: identity' \
  http://localhost:8080/lessons/42
```

Depending on version and configuration, `curl` may automatically add some request headers and auto-decompress the body when using `--compressed`. Check actual requests with `curl -v` when you need to distinguish bytes on the wire from the processed body.

### 14.2. What to Observe

| Group | What to Verify |
| --- | --- |
| **Request** | URI, method, `Accept`, `Accept-Language`, `Accept-Encoding` actually sent |
| **Response status** | `200`, `304`, `406`, or another status; does it fit the contract? |
| **Representation metadata** | Do `Content-Type`, `Content-Language`, `Content-Encoding` match the body? |
| **Cache policy** | `Cache-Control`, `Expires` (if any), and storability/reusability |
| **`Vary`** | Does it list the request headers that actually influenced response selection? |
| **Validator** | `ETag`, `Last-Modified` (if any); is per-variant revalidation handled properly? |
| **Cache observation** | Origin/proxy logs, response `Age`, or CDN-specific cache diagnostic headers if present |
| **Body** | Does it match the client-accepted media type, language, and encoding? |

A response with `Age` can suggest cache involvement, yet **`Age` alone does not prove every hit/miss decision**. Some CDNs provide dedicated diagnostic headers; if not, compare origin logs against requests reaching the cache.

### 14.3. Test Case Matrix

Suppose the server selects variants by `Accept`, `Accept-Language`, and `Accept-Encoding`, with two choices per dimension, and responses are cached when policy permits:

| Case | Request Change | What to Confirm |
| --- | --- | --- |
| T1 | Resend identical JSON/`vi`/gzip request | If fresh, cache **may** serve the stored response |
| T2 | JSON → HTML, keeping language and coding | Stored JSON is not mistakenly used for HTML |
| T3 | `vi` → `en`, keeping media type and coding | Stored Vietnamese is not mistakenly used for English |
| T4 | `gzip` → `identity` | Gzip body is not mistakenly used for client requesting uncompressed |
| T5 | Omit `Accept` | Server picks default per contract and cache matches absent field properly |
| T6 | `Accept` has `q=0` excluding a media type | Excluded representation is not mistakenly used in response selection |
| T7 | Response `Cache-Control: no-store` | Not reused as a stored response, even if `Vary` matches |
| T8 | Stale response with `ETag` | Conditional request and `304` occur for the right variant |
| T9 | Server picks language by cookie | Shared cache must not leak responses across accounts/sessions |
| T10 | Response has `Vary: *` | Cache does not match successfully to reuse that response |

To distinguish a **cache miss due to `Vary`** from a **cache miss due to stale, uncacheable, or policy-blocked response**, record cache state alongside original requests/responses.

## 15. Self-Check Questions

**Question 1.** Server returns JSON and HTML by `Accept` at the same URI. If the cache keys solely by URI, what bug can occur? Which header helps the cache distinguish?

**Question 2.** Does `Vary: Accept-Language` contain the request header name or a list `vi`, `en`?

**Question 3.** Two requests both have `GET /lessons/42`, with `Accept-Encoding` set to `gzip` and `identity` respectively. Why can't the cache arbitrarily send the same body bytes to both?

**Question 4.** A cache stored JSON with `Vary: Accept`. A request with `Accept: text/html` arrives at the same URI. What must the cache check before reusing the JSON version?

**Question 5.** Server returns `Cache-Control: no-store` and `Vary: Accept`. Can the cache store the response for reuse? Why?

**Question 6.** Does `Vary: *` mean "accepts all media types"? Can a cache reuse a response upon matching that `Vary`?

**Question 7.** Origin switches language selection from `Accept-Language` to a cookie, yet still only returns `Vary: Accept-Language`. What problem can happen?

**Question 8.** When JSON and HTML bodies have different bytes, is using the same strong `ETag` appropriate? How does `ETag` differ from `Vary`?

**Question 9.** Why can adding `Vary: User-Agent` to a response that does not depend on `User-Agent` make caching inefficient?

**Question 10.** One call returns `200` from origin and the next returns `200` from cache. What else must be checked to conclude the cache is selecting the right variant?

### Answer Hints

1. The cache can serve JSON to a client wanting HTML or vice versa. `Vary: Accept` helps distinguish requests involved in representation selection.
2. `Vary` contains the **header name `Accept-Language`**; values `vi`, `en` belong to the respective request.
3. Gzip and identity have different body bytes; a client only accepting identity may fail to decompress gzip. `Vary: Accept-Encoding` tells caches to match preferences/codings.
4. Read `Vary` of the **stored response** and compare `Accept` between the request that created it and the new request; they differ, so do not use this JSON version.
5. No. `no-store` forbids storage per cache policy; `Vary` only defines matching conditions when a stored response exists.
6. No. `Vary: *` denotes that matching cannot rely on a specific list of header names; the stored response always fails matching for reuse.
7. Cache may return the wrong translation or personalized content because it compares the wrong input; fix cache policy, possibly using explicit URIs and controlling shared caches.
8. Do not share strong ETags across byte-different representations. `ETag` is a validator; `Vary` decides which requests may reuse a stored representation.
9. `User-Agent` strings vary widely, easily fragmenting the cache into many unnecessary variants.
10. Check status, actual request headers, `Vary`, freshness/`Cache-Control`, metadata/body, and reliable cache hit/miss logs or signals.

## Key Takeaways

- **`Vary` is a response header** listing **request header names** that influenced representation selection or describing selection conditions caches must check.
- **Primary key** usually checks **method + target URI**; **`Vary` adds matching conditions** between the stored response's original request and the current request.
- A server negotiating by `Accept`, `Accept-Language`, or `Accept-Encoding` must declare an appropriate `Vary` to keep caches from returning the wrong format, language, or content coding.
- **`Vary: *` is not a wildcard accepting every format**; it prevents stored responses from matching for reuse under normal rules.
- **`Vary` does not replace `Cache-Control`**: freshness, storability/reusability, private data, and `ETag` revalidation are separate responsibilities.
- With CDNs, reverse proxies, or browser caches, check **headers actually passed across each tier** and the final body reaching the client.

When reading an HTTP journey, connect **URI/method → negotiation request headers → representation selection decision → response `Content-*` → `Vary` → cache policy → reuse or revalidation**. Seeing the full chain helps you explain and fix cache bugs with accurate client–server system semantics.
