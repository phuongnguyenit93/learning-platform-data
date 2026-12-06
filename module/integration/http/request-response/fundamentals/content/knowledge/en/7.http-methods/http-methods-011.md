# Cacheability and its relationship with HTTP methods

**Cacheable** in HTTP refers to **whether a response can be stored and reused to satisfy subsequent requests**, instead of forwarding every request to the origin server and re-transmitting the entire representation. However, three questions must be separated: **does the HTTP method define caching semantics**, **is the specific response eligible to be stored**, and **is the stored response still eligible to be reused for the current request**. Simply answering "GET is cacheable" is insufficient to design caching correctly.

For example, a client sends `GET /catalog/products/42` and receives `200 OK` with `Cache-Control: public, max-age=60`. A compliant cache can return the stored representation for matching GETs within the valid freshness lifetime. If the client sends `PUT /catalog/products/42` modifying the product and the cache observes the success response, the stale GET entry must be **invalidated** under HTTP caching rules. **The PUT response itself does not thereby become a cacheable response**, even though PUT is idempotent.

Two other common misconceptions: **OPTIONS is safe and idempotent yet its responses are not cacheable under HTTP Semantics**, whereas **POST is not safe yet has a case where its response can be cached under very specific conditions**. PATCH also has its own exception in RFC 5789. To get it right, inspect **method, URI, request headers, status, response headers, body, validators, cache keys, and request routing through proxies/CDNs**.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module goals, we walk through the HTTP request-response journey with URL, method, status codes, headers, body, HTTP versions, and connections; and practice reading messages, analyzing caching, redirects, content negotiation, and transport errors so client and server communicate semantically.

After this lesson, you will be able to:

- Distinguish **method cacheability**, **response cacheability**, **freshness**, and **reusability after validation**.
- Read accurately the relationship between caching and **GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS, TRACE, and CONNECT**.
- Explain the special conditions allowing a **POST/PATCH** response to serve subsequent **GET/HEAD** requests while **not automatically serving another POST/PATCH**.
- Use `Cache-Control`, `ETag`, `Last-Modified`, `If-None-Match`, `Age`, `Expires`, `Vary`, and `Content-Location`.
- Understand cache invalidation after **unsafe methods**, along with limitations across proxies/CDNs or multi-tier caches.
- Diagnose `200`, `304`, `206`, `404`, `301/308`, and scenarios involving redirects, content negotiation, personal data, or connection errors.
- Practice using `curl`, HTTP message examples, and Java `HttpClient`.

## 1. What is HTTP caching and who can hold a copy?

A typical HTTP request travels from client through intermediaries to the origin server. **Caches** hold eligible responses to answer future requests faster or save bandwidth.

Common cache locations:

- **Browser cache**: client-side storage on the user's device, able to serve resources without fetching over the network again.
- **Enterprise forward proxy/cache**: may serve multiple clients when policy allows.
- **Reverse proxy or CDN**: cache positioned in front of origin, serving requests from many users.
- **Application-level cache**: Redis, in-memory caches, or database query caches; custom-designed and **do not automatically obey all HTTP caching rules**.

Diagram of a GET cache hit:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP Cache
    participant O as Origin
    C->>K: GET /catalog/products/42
    K->>O: GET /catalog/products/42
    O-->>K: 200 + Cache-Control + body
    K-->>C: 200 + body
    C->>K: GET /catalog/products/42 again
    K-->>C: 200 + fresh stored copy
    Note over O: Origin may never receive the second GET
```

**Cache hit**: satisfying a request from a stored copy. **Cache miss**: no usable entry exists, requiring upstream/origin contact. **Revalidation**: a stored copy exists, yet the origin must be asked whether it is still valid; typically performed via conditional GET.

Separate two distinct realms:

| Mechanism | Standard HTTP cache? | Example |
|---|---|---|
| Browser/shared HTTP cache | Yes, subject to HTTP caching rules and implementation policy | Storing a GET response with `Cache-Control` |
| HTTP-compliant CDN cache | Possible, though often adds custom rules | Caching GET, purging by key |
| Redis business-object cache | Not automatically; managed by application | Storing `ProductDto` by ID |
| Browser CORS preflight cache | **Separate mechanism**, not normal HTTP response caching | `Access-Control-Max-Age` for OPTIONS preflight |

This lesson focuses on **HTTP caching**. Application-layer invalidation or CDNs that do not observe write requests must be addressed through dedicated deployment designs.

## 2. Four distinct conditions: cacheable, stored, fresh, reusable

That a response **can be cached** does not mean every cache will store it immediately or return it for every future request.

| Question | Meaning | What to inspect |
|---|---|---|
| **Does the method allow caching?** | Does HTTP define how to store/reuse responses for this method? | GET, HEAD; special POST/PATCH conditions |
| **Is the response stored?** | Did this specific response pass storage rules? | Final status, directives like `no-store`, shared/private, authorization |
| **Is the response fresh?** | Is the stored copy still within its lifetime without revalidation? | `Cache-Control: max-age`, `s-maxage`, `Expires`, `Date`, `Age` |
| **Does it match the current request?** | Do the key and variants align? Is validation needed before reuse? | Method, target URI, `Vary`, credentials, `If-None-Match` |

### 2.1. A response eligible for storage that has become stale

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-v3"

{"id":42,"name":"Keyboard","stock":8}
```

Within the valid window, a cache can serve this copy without contacting origin. Once its freshness expires, the cache **does not automatically discard it**. A stale copy can be **revalidated** using `If-None-Match: "product-v3"`; on receiving `304 Not Modified`, the cache can continue serving the stored body after updating metadata per rules.

This is why **cacheable differs from fresh**. Nor is every stale response allowed to be served while awaiting origin: check directives and stale-serving rules.

### 2.2. Do not equate a cache hit with "the server ran the request"

When a cache serves GET from storage, the origin may **receive no new request**. Therefore, never put business logic that must run on every page view inside a GET handler expecting guaranteed execution; that violates both caching principles and safety if the action is a business transaction.

## 3. Relationship between methods and cacheability

Methods have distinct **safe**, **idempotent**, and **cacheable** properties. These concepts are semantically independent.

| Method | Safe? | Idempotent? | Response cacheability |
|---|---|---|---|
| **GET** | Yes | Yes | **Yes**, when response satisfies storage/reuse rules |
| **HEAD** | Yes | Yes | **Yes**, used for HEAD and can help freshen stored GET metadata |
| **POST** | No | Not by default | **Under special conditions**: explicit freshness + `Content-Location` equal to target URI |
| **PUT** | No | Yes | **Not cacheable**; may invalidate stale GET/HEAD responses |
| **PATCH** | No | Not by default | **Under special conditions per RFC 5789**: explicit freshness + `Content-Location` equal to target URI |
| **DELETE** | No | Yes | **Not cacheable**; may invalidate stale GET/HEAD responses |
| **OPTIONS** | Yes | Yes | **Not cacheable** under HTTP Semantics |
| **TRACE** | Yes | Yes | **Not cacheable** under HTTP Semantics |
| **CONNECT** | No | Not by default | **Not cacheable**; success response transitions to tunnel |

In RFC 9110, **general caching semantics** are defined for **GET, HEAD, and POST**; PATCH adds cacheability definitions in RFC 5789. Extension methods are only considered cacheable when their semantics allow it and caching requirements are met; **never infer cacheability merely from having a response body or a 200 status**.

Examples of false conclusions:

- "GET is safe so every GET response can be cached." **False**: a response can carry `no-store`, be ineligible for shared caches, or violate other conditions.
- "PUT is idempotent so store the PUT response to serve GET." **False**: PUT responses are not cacheable under HTTP Semantics.
- "POST is unsafe so its responses can never be cached." **False**: a strictly constrained exception exists.
- "OPTIONS is safe so the browser HTTP cache can reuse OPTIONS responses." **False**: CORS preflight uses its own separate cache, not standard HTTP response caching.
- "304 has no body so there is nothing to cache." **Misunderstanding**: 304 is a validation signal for an already stored representation; the cache merges updated metadata per rules.

**Safety** asks whether the client requested a state change. **Idempotency** describes the effect of repeating identical requests. **Cacheability** governs how a response can be stored and reused. Never use one property to deduce the other two.

## 4. GET: the most common caching case

`GET` requests a resource representation. It is the method with the most widely used caching semantics.

Request:

```http
GET /catalog/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-v3"
Content-Length: 37

{"id":42,"name":"Keyboard","stock":8}
```

In this example:

1. **`GET`** is a method eligible for cacheable responses.
2. **Target URI** identifies the representation to store.
3. **`200 OK`** is a successful response carrying a JSON body.
4. **`Content-Type`** indicates the media type of the body.
5. **`Cache-Control: public, max-age=60`** states freshness and eligibility for shared caches if other conditions hold.
6. **`ETag`** enables validation once the stored copy becomes stale.
7. **`Content-Length`** is the ASCII byte length of the sample body; for Unicode characters, measure UTF-8 octets, not character count.

Note: real HTTP/1.1 responses also carry framing, `Date` added by origin/proxy, and implementation-specific metadata; the example is simplified to focus on caching.

### 4.1. Cache key: method + target URI + variants

A cache must match which stored response belongs to which request. Under RFC 9111, the **primary cache key** consists of the **request method and target URI**. `Vary` can extend matching criteria to specific request headers that influenced representation selection.

Example of two URIs:

```text
GET /catalog/products/42
GET /catalog/products/42?currency=VND
```

These are **two distinct target URIs**. Two GETs to the same URI with different `Accept-Language` values may require separate cached variants when the server returns `Vary: Accept-Language`. If a cache key ignores a parameter affecting data, it risks serving the wrong representation.

Specifically: a **URL fragment** like `#details` is not transmitted to the HTTP origin as part of the request target; it is not an HTTP server-side representation key.

### 4.2. Not every GET is stored

Example private response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"u42","balance":1000}
```

`no-store` instructs caches not to store the message under applicable rules. This is still **GET**, a method with caching semantics, yet **this specific response is ineligible for storage**. Separate method properties from per-response directives.

## 5. HEAD: metadata can be cached and helps freshen stored GET entries

`HEAD` requests the metadata matching GET **without receiving response content**. Example:

```http
HEAD /manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v8"
Cache-Control: public, max-age=300

```

`Content-Length: 5242880` can report the size of the **corresponding GET body**, even though HEAD sends no 5 MiB PDF.

**HEAD responses are cacheable** per HTTP rules. A HEAD response can:

- Satisfy a subsequent HEAD request if the stored entry matches and remains fresh.
- Provide metadata and validators to **update an already stored GET response**, under RFC 9111's "freshening responses with HEAD" rules, when matching conditions hold.
- Let clients verify content type, size, or version without downloading the body.

However, **HEAD does not fabricate a missing GET body**. If a cache only holds a HEAD response, it must not treat that metadata alone as a complete representation for GET. If metadata/validators mismatch the stored GET body, the cache must handle the stored entry per rules rather than blindly splicing new metadata onto an old body.

### 5.1. Example of HEAD checking validators

```text
Cache previously stored:
  GET /manual.pdf → PDF body + ETag "manual-v8"

Later, cache receives:
  HEAD /manual.pdf → ETag "manual-v8", valid metadata

Cache may use HEAD to freshen the stored GET's metadata
  under RFC 9111 rules, though no new PDF arrives from HEAD.
```

Never assume sending HEAD to origin refreshes all CDNs simultaneously. A cache can only act on messages it actually receives, and behavior still depends on keys, validators, and entry state.

## 6. POST: responses are cacheable under strict conditions

`POST` normally asks the target resource to **process request content according to its own semantics**. It is **not safe** and **not idempotent by default**: for instance, sending `POST /orders` twice can create two orders. Nevertheless, RFC 9110 provides an important exception:

> A POST response is **cacheable only when it includes explicit freshness information and a `Content-Location` matching the target URI of the POST**. Such a cached response may satisfy a **subsequent corresponding GET or HEAD**, **never another POST**.

### 6.1. Example of POST updating a summary and returning the target URI's representation

Suppose an API allows requesting a summary rebuild at `/reports/summary` and returns the current representation of that resource:

```http
POST /reports/summary HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 16

{"rebuild":true}
```

If the server genuinely returns the current representation of **that exact target URI**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /reports/summary
Cache-Control: public, max-age=60
ETag: "summary-v12"
Content-Length: 32

{"month":"2026-11","orders":250}
```

Key requirements:

1. **Explicit freshness**: e.g., `Cache-Control: max-age=60`.
2. **`Content-Location` matching target URI**: `/reports/summary`, indicating the response is presented as the representation of that URI, not an arbitrary new resource.
3. **Satisfies remaining caching rules**: no `no-store`, no shared-cache auth violations, proper keys, and other conditions.

When met, caches **may reuse this representation to serve subsequent GET/HEAD requests** to `/reports/summary`. This **does not** mean every proxy implements this optimization, and certainly **does not** permit skipping a subsequent POST just because the request body matches.

**Especially when POST carries query parameters in its body**, ensure the returned representation genuinely represents the target URI. If two POSTs with different bodies to `/reports/summary` return results inconsistent with a GET to that URI, setting `Content-Location` to the target breaks cache keys/semantics. Consider encoding identifying parameters into the URI or disabling caching if consistency cannot be guaranteed.

### 6.2. Order-creation POST and Location vs. Content-Location

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sku":"KB-01","quantity":1}
```

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"CREATED"}
```

**`Location: /orders/123`** usually indicates the URI of the created resource. It is **not synonymous** with `Content-Location: /orders`. Never treat an order-creation POST response as a cacheable response for `GET /orders/123` merely because `Location` is present.

To let users view the order, the server can redirect with `303 See Other` so the client sends GET to `/orders/123`. That subsequent GET has its own caching policy appropriate to user permissions and data sensitivity. **Order-creation POSTs are never reused to answer repeated POSTs**; deduplication requires an idempotency key or another API-defined mechanism.

## 7. PATCH: caching exception defined in RFC 5789

`PATCH` requests applying a set of changes described by a **patch document**. PATCH responses are **not cacheable by default**, yet RFC 5789 allows a specific case:

- The response has **explicit freshness information**.
- The response has **`Content-Location` equal to the PATCH Request-URI**, indicating the returned content is a representation of the target resource.
- Other HTTP caching requirements are satisfied.
- A stored PATCH response **may only serve subsequent GET/HEAD requests**, **never another PATCH**.

Example:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
Content-Length: 22

{"displayName":"Linh"}
```

Server applies it and returns the updated representation of that resource:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /profiles/u42
Cache-Control: private, max-age=30
ETag: "profile-v8"
Content-Length: 33

{"id":"u42","displayName":"Linh"}
```

Because profile data is personal, the example uses `private` to separate client-private caches from shared caches. Where an API genuinely meets RFC 5789/9111 conditions, the response can populate representations for future GET/HEAD requests. **Never assume a `204 No Content` response creates a cacheable GET body**: `204` has no content to reuse as a GET representation.

### 7.1. JSON Patch / JSON Merge Patch do not decide caching on their own

| PATCH content | Media type | Patch behavior | Automatically makes response cacheable? |
|---|---|---|---|
| `[{"op":"replace","path":"/name","value":"Linh"}]` | `application/json-patch+json` | Replaces a value via JSON Pointer | No |
| `{"displayName":"Linh"}` | `application/merge-patch+json` | Applies merge patch to object | No |

The media type describes **how the server executes changes**, not eligibility for caching. Caching a PATCH response under the exception still requires freshness and a `Content-Location` matching the target URI.

### 7.2. Atomicity, idempotency, and caching are three separate concerns

Under RFC 5789, a PATCH must be applied **atomically** (all changes or none). Yet PATCH is **not idempotent by default**: array-append operations can create duplicates when repeated. And PATCH responses are **only conditionally cacheable**. None of these three properties substitutes for another.

## 8. PUT and DELETE: responses are uncacheable, yet invalidate stale cache entries

`PUT` creates/replaces state at the target URI; `DELETE` asks to disassociate the target resource from its current functionality. Both are **idempotent** in HTTP semantics, yet **not safe**, and their responses are **not cacheable**.

### 8.1. PUT does not create a cacheable GET response

```http
PUT /catalog/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"id":42,"name":"Keyboard","stock":9}
```

Server succeeds:

```http
HTTP/1.1 204 No Content
Cache-Control: max-age=600

```

**Do not expect `max-age=600` to turn a PUT response into a cacheable GET entry**. PUT lacks GET-style response caching semantics. The header may appear in the response, yet grants caches no authority to reuse the PUT response as a GET representation.

Conversely, a successful PUT can render an earlier cached `GET /catalog/products/42` stale. An HTTP cache observing a non-error response for an unsafe method performs **invalidation** per RFC 9111.

### 8.2. DELETE also has no cacheable response

```http
DELETE /catalog/products/42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content

```

After a successful DELETE, a cache storing a GET response for the target URI must perform invalidation when it observes the request/response. A subsequent GET may see `404 Not Found` or `410 Gone`, **though that does not prove data was physically erased from backups**.

`404` and `410` are evaluated as **subsequent GET responses** with their own caching rules; they do not make DELETE responses cacheable.

## 9. Unsafe methods and cache invalidation rules

Under [RFC 9111, Section 4.4](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4), a cache observing a **non-error response** for an **unsafe method** request must invalidate stored responses associated with the **target URI** per standard rules. URIs indicated by `Location` or `Content-Location` may also fall within invalidation scope if conditions hold, notably prohibiting arbitrary cross-host invalidation.

Methods that typically trigger invalidation:

- **POST** when requesting a potentially state-changing operation.
- **PUT** when creating or replacing a representation.
- **PATCH** when applying partial changes.
- **DELETE** when removing a resource association.
- **Extension unsafe methods** recognized by the cache as unsafe.

Diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog/products/42
    K->>O: GET /catalog/products/42
    O-->>K: 200 + ETag "v3" + old body
    K-->>C: 200 + old body
    C->>K: PUT /catalog/products/42 + new body
    K->>O: PUT /catalog/products/42
    O-->>K: 204 No Content
    Note over K: Invalidate stored GET for target URI
    K-->>C: 204 No Content
    C->>K: GET /catalog/products/42
    K->>O: GET /catalog/products/42 because old entry was invalidated
    O-->>K: 200 + ETag "v4" + new body
    K-->>C: 200 + new body
```

**Non-error response** refers to a response indicating the unsafe request was handled at a non-error level per standard rules. Do not assume `500` always triggers cache invalidation, yet also **never assume `500` proves the server did not commit**: a failure may have occurred after state mutated. Critical systems need additional reliable invalidation/business reconciliation mechanisms.

### 9.1. A cache only invalidates what it can see

A crucial deployment point: a cache can only apply invalidation rules automatically to requests/responses it **actually observes** or is explicitly notified about.

```text
Client ── GET ──► CDN ──► Origin
Client ── PUT ──────────► Origin (bypasses CDN)
```

If PUT goes straight to the origin while the CDN never sees the write, the CDN's old GET copy **can stay fresh until its timer expires**. That is one reason CDNs offer purge APIs, invalidation webhooks, versioned URLs, or bounded TTL strategies.

**Never assume HTTP automatically broadcasts cache-eviction events to every proxy/CDN on the Internet.** RFC 9111 specifies cache behavior for messages the cache actually handles; independent cache tiers still need explicit coordination.

### 9.2. Different URIs can display the same data

`GET /products/42`, `GET /catalog?category=keyboard`, and `GET /home` can all show the same product. PUT/DELETE to `/products/42` does not mean standard HTTP automatically knows every dependent URL and invalidates them all. APIs need thoughtful key planning, tag-based purges, derived data updates, or well-chosen TTLs.

## 10. Cache-Control: common directives and misconceptions

**`Cache-Control`** is the primary response/request header for HTTP caching. It does not change method semantics, yet instructs caches on storage, validation, and reuse.

| Directive | General meaning | Notes |
|---|---|---|
| `max-age=60` | Specified freshness lifetime of 60 seconds | Must still account for current age and other rules |
| `s-maxage=120` | Freshness lifetime specifically for **shared caches** | Takes precedence over `max-age` in shared caches |
| `public` | Allows shared caches to consider storing in spec-permitted scenarios | Does not override other rules or bypass security |
| `private` | Response is for private cache only; shared caches must not store per rules | Suits most personal data |
| `no-store` | Requests not storing the associated request/response per rules | Stronger than `no-cache` regarding storage |
| `no-cache` | **May be stored**, yet must successfully revalidate before reuse | Does not mean "do not store" |
| `must-revalidate` | Once stale, must successfully revalidate before reuse per rules | Useful when arbitrary stale serving is forbidden |
| `max-age=0` in request | Client requests a copy at most 0 seconds old per directive | Not identical in all respects to `no-store` |
| `only-if-cached` in request | Client wants only a cached answer, without contacting upstream | Can lead to `504 Gateway Timeout` if no usable entry exists |

### 10.1. no-cache differs from no-store

This is the most common misunderstanding:

```http
Cache-Control: no-cache
```

**Does not mean "never store."** A cache may store the response, yet before reusing it must revalidate per rules. For instance, with an ETag, the cache queries origin, receives `304 Not Modified`, and uses the stored body.

Meanwhile:

```http
Cache-Control: no-store
```

directs caches not to store the message under applicable rules. For highly sensitive data, combine with application and device-level protections; `no-store` is an **HTTP directive**, not a tool that wipes logs, memory dumps, or browser history.

### 10.2. private differs from public

```http
Cache-Control: private, max-age=60
```

The response may be stored in a **private cache** such as the user's browser, yet must not be stored by shared caches per rules. This suits most APIs returning account data.

```http
Cache-Control: public, max-age=60
```

Use only for representations safe to share broadly. **Never mark private data public just to make a CDN faster.**

### 10.3. s-maxage and separating private vs. shared caches

In a response containing:

```http
Cache-Control: public, max-age=30, s-maxage=120
```

Browsers/private caches normally evaluate `max-age=30`, whereas shared caches can use `s-maxage=120` per rules. Never apply this mechanically if the response also contains directives, authorization, or conditions affecting storage.

## 11. Freshness: max-age, Expires, Date, and Age

**Freshness** describes the window during which a cache can treat a representation as new enough to serve per rules without querying origin each time. It does not guarantee origin data stayed unchanged during that window.

Common headers:

| Header | Role |
|---|---|
| `Date` | Timestamp when the HTTP response was generated by the server |
| `Cache-Control: max-age=N` | Specifies a freshness lifetime of N seconds |
| `Expires` | Absolute expiration timestamp, if not overridden by higher-priority directives |
| `Age` | Estimated time the response has existed in caches since generation/validation |
| `ETag` / `Last-Modified` | Validators helping verify whether a stale copy remains usable |

Example:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=120
Age: 30
ETag: "catalog-v12"

```

In a simplified illustrative calculation, the response has an **estimated age of 30 seconds**, leaving roughly **90 seconds** of its 120-second freshness lifetime before accounting for full RFC 9111 `current_age` and delay formulas. Do not treat this simple subtraction as replacing the full specification formula.

### 11.1. Expires vs. max-age

```http
Cache-Control: max-age=120
Expires: Sun, 29 Nov 2026 11:00:00 GMT
```

When a valid `max-age` is present, it generally takes precedence over `Expires` for freshness lifetime. `Expires` remains helpful for legacy clients/systems, though avoid emitting conflicting values without reason.

### 11.2. Heuristic freshness

When a response lacks explicit freshness info, RFC 9111 permits **caches to estimate freshness (heuristic)** under bounded conditions, especially for statuses allowing heuristic caching. Caches may base estimates on `Last-Modified` and implementation rules.

**Never assume "no `Cache-Control` means never cached" or "no `Cache-Control` means cached forever."** Outcomes depend on status, method, headers, shared/private policy, and defaults. For important business APIs, emit explicit caching policies rather than relying on heuristics.

## 12. ETag, Last-Modified, and 304: revalidating stored responses

Once a stored GET entry becomes stale, a cache can send a **conditional** request to avoid re-downloading the entire body.

### 12.1. Conditional GET with If-None-Match

Suppose the cache holds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-v12"
Cache-Control: public, max-age=60

{"count":42}
```

When revalidation is needed:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

If the current representation still matches the validator for this request:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=60

```

**`304` carries no response content.** The cache updates metadata per RFC 9111 and serves the stored representation body when appropriate. It avoids asking the server to resend JSON.

Diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    Note over K: Holds GET body + ETag v12, now stale
    C->>K: GET /catalog
    K->>O: GET /catalog + If-None-Match v12
    O-->>K: 304 Not Modified + metadata
    Note over K: Update metadata, keep body from valid stored copy
    K-->>C: 200 OK + stored body
```

A cache can return `200` with the stored body to the client even though it just received `304` from origin, because **`304` handles revalidation between cache and origin**, while the client receives the full representation if needed. If the client itself sent the conditional GET with ETag, it can directly receive `304` and use its own stored copy.

### 12.2. If-Modified-Since and Last-Modified

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 09:30:00 GMT

```

The server can use `Last-Modified` to determine whether the representation changed. Compared to ETag, timestamps can suffer resolution limits and clock skew, so **ETag is usually better for precise version matching**.

In conditional GET, when both `If-None-Match` and `If-Modified-Since` are present, `If-None-Match` takes precedence under precondition rules. Do not treat the two checks as always evaluated independently.

### 12.3. If-None-Match differs from If-Match

| Header | Commonly used when | Meaning |
|---|---|---|
| `If-None-Match: "v12"` | GET/HEAD revalidation | If representation unchanged, may receive `304` |
| `If-Modified-Since` | GET/HEAD revalidation | Check against modification timestamp |
| `If-Match: "v12"` | Conditional PUT/PATCH/DELETE | Execute only if current version matches strong ETag |
| `If-None-Match: *` | Create-only PUT | Create only if target has no current representation, per contract |

`If-Match` uses **strong comparison** of ETags; `If-None-Match` uses **weak comparison rules** for non-matching conditions. Never use GET revalidation as a substitute for lost-update protection on write operations.

## 13. Vary and content negotiation: same URI does not guarantee same representation

A single URL can return multiple variants:

- `Accept: application/json` receives JSON.
- `Accept: text/html` receives HTML.
- `Accept-Language: vi` receives Vietnamese.
- `Accept-Language: en` receives English.
- `Accept-Encoding: gzip` receives a body compressed with the supported content coding.

The server can advertise:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language, Accept
Cache-Control: public, max-age=300

{"message":"Xin chào"}
```

**`Vary`** tells caches which request headers participated in selecting the representation. Caches must match those listed headers when selecting a stored response for a new request.

Example:

```text
GET /greetings
  Accept-Language: vi
  → Vietnamese response, Vary: Accept-Language

GET /greetings
  Accept-Language: en
  → English response

If cache ignores Vary, users may receive the wrong variant.
```

Not every user/tenant distinction can be solved solely with `Vary`. For private data, you still need authorization, proper cache keys, and `Cache-Control: private` or `no-store`. Never throw every possible header into `Vary` "just to be safe": that fragments caches and causes unintended behavior.

### 13.1. Special `Vary: *`

`Vary: *` means representation selection cannot be described by a standard list of request headers; caches must not reuse that response for subsequent requests under normal matching rules. When an API needs effective caching, design representation selection around finite request headers or distinct URIs.

### 13.2. Content-Type differs from Accept

`Accept` is a request header stating which **response media type** the client wants. `Content-Type` in requests with a body (like POST/PATCH) describes the **media type of the submitted body**. Response `Content-Type` describes the actual returned body. Never conflate these three roles when analyzing caching and content negotiation.

## 14. Which status codes matter most for caching?

Method is not the sole factor: **status** shapes storage eligibility and how responses are reused.

| Status | Relationship with caching |
|---|---|
| `200 OK` | Very common for GET; cacheable when conditions are met |
| `203 Non-Authoritative Information` | Has standard caching/heuristic rules |
| `204 No Content` | Carries no body; cacheable in some scenarios per method/status, yet cannot provide a body to serve full GETs |
| `206 Partial Content` | May store/reuse **range responses** under dedicated rules |
| `301 Moved Permanently` | Usually permits heuristic caching per standard |
| `302 Found` | Cacheable when explicit conditions/freshness hold; not by default |
| `303 See Other` | Check cache policy and redirect semantics; not identical to GET 200 |
| `304 Not Modified` | Freshens metadata of a stored response; **contains no body** |
| `307 Temporary Redirect` | Cacheable under appropriate conditions/freshness |
| `308 Permanent Redirect` | Usually permits heuristic caching per standard |
| `404 Not Found` | **Can be cached** (often called negative caching) under conditions |
| `405 Method Not Allowed` | Has status-level heuristic caching rules, yet still depends on method and response |
| `410 Gone` | Can be cached per conditions/status |
| `429 Too Many Requests` | Do not assume automatic caching from status; inspect directives and applicable rules |
| `500/502/503/504` | Do not conclude "cacheable because it has a status"; check rules and policy |

### 14.1. 404 may not immediately hit origin again

A `GET /missing` response returning `404 Not Found` can be cached. Consequently, after creating a resource **that previously returned 404**, clients may still see a stale negative cache entry without invalidation or an appropriate TTL.

Example:

```http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=30

```

A compliant cache may retain this response for the specified freshness lifetime. When debugging "just created yet GET still returns 404," inspect cache hits, TTLs, URIs, and PUT/POST routing rather than assuming origin failed to create it.

### 14.2. Redirects can be cached

`301` and `308` can be stored per rules, causing clients to keep redirecting to the old target URI even after origin config changes. `302` and `307` generally require explicit freshness conditions to be cached as intended. When designing resource redirects, weigh lifetime carefully, especially during migrations.

**Do not conclude that because a 301/308 redirect is cacheable, every method at the new URI is safe to retry.** Redirects can alter target URIs and occasionally method handling depending on status; redirect caching differs from write idempotency.

## 15. Range requests: 206 Partial Content and combining stored slices

HTTP GET can request part of a representation via `Range`, useful for large downloads or resuming downloads.

```http
GET /videos/tutorial.mp4 HTTP/1.1
Host: media.example.com
Range: bytes=0-1023

```

If the server supports ranges and honors it:

```http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 0-1023/8192
ETag: "video-v4"
Content-Length: 1024

...first 1024 octets...
```

`206` **is not a complete representation**. Caches can store partial responses or combine multiple ranges under RFC 9111 rules, yet must verify validators and slice compatibility before combining. Never serve just the first 1024 bytes as the full body for a GET without `Range`.

### 15.1. If-Range prevents splicing different versions

```http
GET /videos/tutorial.mp4 HTTP/1.1
Host: media.example.com
Range: bytes=1024-2047
If-Range: "video-v4"

```

`If-Range` asks the server to return the range only if the representation still matches the validator; otherwise, the server can return the full new representation per rules. This prevents mixing bytes from two different file versions.

**Range is a partial-read mechanism for GET**, not permission to use `Content-Range` for partial writes via ordinary PUT. Both directions carry distinct semantics.

## 16. Redirects, caching, and methods after redirection

A GET request can receive a redirect:

```http
GET /docs/latest HTTP/1.1
Host: docs.example.org

HTTP/1.1 301 Moved Permanently
Location: /docs/2026

```

Caches can store redirect responses depending on status conditions and cache policy. The client follows `Location` with a new GET to the target URI; the target URI's representation carries its own cache policy.

| Redirect | Method notes | Cache notes |
|---|---|---|
| `301` | Permanent move; historical exception switching POST to GET in some clients | Cacheable per status rules |
| `302` | Temporary; some clients switch POST to GET historically | Use explicit freshness if caching is desired |
| `303` | Usually directs client to retrieve result via GET | Result URI's response has its own cache policy |
| `307` | Must preserve method when following | Cache per applicable conditions; does not make write methods safe |
| `308` | Must preserve method when following | Cacheable per status rules |

An important pattern is **POST/Redirect/GET (PRG)**:

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 + order response cache policy
    Note over C: Refreshing result page does not repeat POST
```

**PRG does not make POST cacheable or idempotent.** It merely separates the create/edit command from reading the outcome via GET. For personal order data, the GET response needs `private`/`no-store` or an appropriate policy.

## 17. CORS preflight: OPTIONS has its own cache, not the HTTP cache

For cross-origin browser requests, certain methods/headers trigger a **CORS preflight**. The browser may send:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

The server may return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Here **`Access-Control-Max-Age`** configures the browser's **CORS preflight cache** per the Fetch Standard. It **does not make OPTIONS responses cacheable under HTTP Semantics** and is not equivalent to `Cache-Control: max-age=600` on a GET response.

| Mechanism | Question it answers | Primary headers |
|---|---|---|
| HTTP GET cache | Can a resource representation be reused? | `Cache-Control`, `ETag`, `Age`, `Vary` |
| CORS preflight cache | Can the browser reuse a cross-origin policy check? | `Access-Control-Max-Age` and CORS headers |
| API authorization | Does the caller have permission to read/write the resource? | Credentials, tokens, cookies, and server logic |

**A successful CORS preflight does not prove the actual PATCH succeeded**, and a preflight cache entry must never be used as a GET representation of the resource.

## 18. HTTP/1.1, HTTP/2, and HTTP/3: caching semantics remain unchanged

HTTP versions differ in framing and connections, yet **method semantics, status, `Cache-Control`, `ETag`, `Vary`, and core caching still apply**.

| Version | Message form | What caches must understand |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; framed by `Content-Length`, chunked, or other valid rules | Cache keys use method/URI/headers/status, not a single TCP read |
| **HTTP/2** | Pseudo-headers and HEADERS/DATA frames across multiplexed TCP streams | Cache uses `:method`, target `:scheme`/`:authority`/`:path`, and response metadata |
| **HTTP/3** | HTTP over QUIC streams/frames | Caching semantics stay identical, independent of QUIC packets |

Example GET request in pseudo-header form:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /catalog/products/42
accept = application/json
```

The response still carries `:status = 200` and corresponding caching headers. HTTP/2 and HTTP/3 do not use HTTP/1.1's `Transfer-Encoding: chunked` to delimit bodies; let the HTTP library handle framing.

### 18.1. TLS and proxies do not create cache policies

HTTPS protects traffic in transit, yet **does not guarantee browsers will refrain from storing sensitive data**. A proxy that does not decrypt normal end-to-end TLS cannot apply HTTP caching to HTTPS content inside the tunnel unless authorized interception/decryption is configured; meanwhile, a CDN/reverse proxy terminates TLS at the edge and caches responses per system config.

A cache hit is also not a new request to origin. When analyzing logs, cross-reference browser, CDN, reverse proxy, and origin layers rather than guessing from socket counts.

### 18.2. Connection errors differ from HTTP statuses

- **DNS/TCP/QUIC/TLS/timeout before a response:** the client has no valid HTTP status.
- **`304 Not Modified`:** an HTTP response exists, serving revalidation, with no content.
- **`502/504` from gateway:** an HTTP response from an intermediary exists; insufficient alone to know whether origin has a new representation.
- **Origin `200` yet CDN still serves old body:** likely caused by freshness, invalidation, or misconfigured cache keys, not necessarily an origin bug.

## 19. Data safety when using shared and private caches

Caches can serve many users. Misconfiguration can expose Account A's data to User B, **even though GET is safe and idempotent**.

Principles:

1. **Public data:** enable shared caching only when the response is safe to share, cache keys are complete, and headers are accurate.
2. **Private data:** consider `Cache-Control: private` or `no-store`, and keep user-specific info out of shared caches.
3. **Authorization:** shared caches handling requests with `Authorization` must follow RFC 9111 storage/reuse restrictions; directives allowing conditional sharing never replace auth/authorization.
4. **Cookies:** presence of `Cookie` does not automatically disable all HTTP caching under the standard; endpoints must still emit accurate cache policies to avoid exposing personal content.
5. **Vary and keys:** include the exact headers affecting representation selection; never cache solely by URI if the body varies by tenant, currency, or permissions.
6. **Query strings:** URIs with query parameters remain cacheable when rules match; never assume query strings shield sensitive data.
7. **Invalidation:** writes updating shared data may require purging list, summary, and variant pages beyond the target URI's default invalidation scope.
8. **Log hygiene:** cache headers, URIs, and queries can end up in logs; avoid embedding passwords or tokens in URLs.
9. **Check Origin/CORS:** CORS controls cross-origin script reads; it **does not replace** HTTP caching policies or access control.
10. **Minimize stale risk:** for time-sensitive data such as balances or trading prices, choose TTLs, revalidation, and consistency per business contract.

### 19.1. Do not treat no-store as physical data erasure

`Cache-Control: no-store` instructs HTTP caches not to store data. It **does not instruct** databases, logging systems, backups, browser download folders, or components outside HTTP caches to physically wipe data. If the application has data-deletion policies, implement and verify them separately.

## 20. Hands-on with cURL: observing statuses, cache headers, and 304

`example.com`/`api.example.com` domains below are illustrative only. Do not assume live endpoints exist. Practice in a controlled test environment.

### 20.1. GET and inspecting response cache policy

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/catalog/products/42'
```

Read `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Date`, `Age`, and status. **`-i` prints headers and body**; it does not turn GET into HEAD.

To inspect intermediaries, run twice and compare `Age` or CDN diagnostic headers. Note that **standard cURL has no automatic browser HTTP cache**, so two separate cURL commands still send two network requests to server/CDN even when `max-age` is set.

### 20.2. Conditional GET using ETag

```bash
# Suppose the previous GET returned ETag: "product-v3"
curl -i \
  -H 'If-None-Match: "product-v3"' \
  'https://api.example.com/catalog/products/42'
```

If the server matches the validator against the current representation, it can return `304 Not Modified` with no body. **cURL does not retain the previously cached representation**, so save the body from the earlier GET yourself if you need to view content.

### 20.3. HEAD reading metadata only

```bash
curl -I \
  'https://api.example.com/catalog/products/42'
```

`-I` sends an actual HEAD; `Content-Length` may describe the corresponding GET body, yet HEAD downloads no body. Do not confuse with `curl -i`.

### 20.4. Request no-cache and no-store

```bash
curl -i \
  -H 'Cache-Control: no-cache' \
  'https://api.example.com/catalog/products/42'

curl -i \
  -H 'Cache-Control: no-store' \
  'https://api.example.com/catalog/products/42'
```

These are client-sent **request directives**; they do not rewrite the response cache policy advertised by origin. `no-cache` requires validation before reuse per rules; `no-store` directs not storing the message. Exact outcomes still depend on caches, request path, and configuration.

### 20.5. Comparing content negotiation

```bash
curl -i \
  -H 'Accept-Language: vi' \
  'https://api.example.com/greetings'

curl -i \
  -H 'Accept-Language: en' \
  'https://api.example.com/greetings'
```

If origin chooses representations by language, verify `Vary: Accept-Language`. If a CDN/shared cache returns the wrong language, cache keys or `Vary` handling may be misconfigured.

### 20.6. Debugging path and redirects

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/docs/latest'
```

`-v` shows connection steps, request/response headers, and redirects. Avoid `-L` by default when analyzing individual `3xx` responses; when following redirects, inspect the new URI and cache policy of both the redirect and target representation.

In Windows PowerShell 5.1, use `curl.exe` to invoke real cURL rather than the `curl` alias. `\` line continuations follow Unix shell syntax; in PowerShell, use matching syntax or write on one line.

## 21. Java HttpClient (Java 11+): conditional GET and reusing stored bodies

`java.net.http.HttpClient` helps send requests and inspect response statuses/headers and cache directives, yet **do not assume the JDK HttpClient provides a full browser-like persistent HTTP cache out of the box**. The example below **stores the representation and ETag in memory manually** to illustrate revalidation.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ConditionalGetExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        URI uri = URI.create(
                "https://api.example.com/catalog/products/42");

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest initial = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                initial,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (first.statusCode() != 200) {
            System.out.println("GET failed: " + first.statusCode());
            return;
        }

        String storedBody = first.body();
        String etag = first.headers().firstValue("ETag").orElse(null);
        System.out.println("Initial body: " + storedBody);
        System.out.println("Cache-Control: "
                + first.headers().firstValue("Cache-Control").orElse("(absent)"));

        if (etag == null) {
            System.out.println("No ETag to send conditional GET.");
            return;
        }

        HttpRequest validation = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("If-None-Match", etag)
                .GET()
                .build();

        HttpResponse<String> next = client.send(
                validation,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (next.statusCode() == 304) {
            // 304 has no body; reuse stored copy after valid validation.
            System.out.println("Retained body: " + storedBody);
        } else if (next.statusCode() == 200) {
            storedBody = next.body();
            System.out.println("New body: " + storedBody);
        } else {
            System.out.println("Status to handle: " + next.statusCode());
        }
    }
}
```

**Explanation:**

- `.GET()` selects the GET method, carrying caching semantics.
- The ETag from the first response is sent in `If-None-Match` on the next request.
- `304` **has no new JSON body**; the example keeps `storedBody`. On `200`, it uses the new body.
- `Redirect.NEVER` inspects redirects rather than silently following to an unverified URI.
- `Cache-Control` is printed for analysis; this example **is not a complete cache implementation**: it does not calculate freshness, `Age`, `Vary`, authentication rules, `no-store`, or eviction. In production, use a spec-compliant cache or appropriate library/system.
- When `client.send(...)` throws `IOException`/`InterruptedException` before a response, there is no HTTP status to analyze; do not label it `500`.

Using `example.com` here is for syntax illustration only; real execution requires an API you control. Never store sensitive data in `storedBody` in production if cache policy forbids it.

### 21.1. HEAD and contentless responses

To observe HEAD in Java:

```java
HttpRequest head = HttpRequest.newBuilder()
        .uri(uri)
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<Void> meta = client.send(
        head, HttpResponse.BodyHandlers.discarding());

System.out.println(meta.statusCode());
System.out.println(meta.headers()
        .firstValue("ETag").orElse("(absent)"));
```

This snippet reuses `uri` and `client` from above. A HEAD response has no body, yet still provides status and metadata. **Never use a standalone HEAD response to fabricate a GET body that was never downloaded.**

## 22. Method-aware cache diagnostic workflow

When clients report "stale data," "not caching," or "cached another user's data," walk through these steps:

1. **Identify the real method**: GET/HEAD or POST/PUT/PATCH/DELETE/OPTIONS? Do not guess method from endpoint names.
2. **Check target URI and cache key**: Are scheme, authority, path, and query accurate? Are there `Vary` variants?
3. **Read status first**: `200`/`206`/`304`/`404`/redirect? Is the body actually complete?
4. **Read response directives**: Does `Cache-Control` contain `no-store`, `private`, `no-cache`, `max-age`, or `s-maxage`?
5. **Compute freshness properly**: What do `Age`, `Date`, `Expires`, and response generation time indicate? Is it stale?
6. **Check validators**: `ETag`, `Last-Modified`, `If-None-Match`; was `304` paired with the right stored body?
7. **Check permissions and personal data**: Did a shared cache see `Authorization`/cookies? Did one user's representation leak to another?
8. **If POST/PATCH is expected to cache**: Does it have **explicit freshness** and **`Content-Location` equal to target URI**, and is the response truly that URI's representation?
9. **If PUT/PATCH/POST/DELETE just ran**: Did the cache observe the non-error response and invalidate matching URIs? Are there multiple dependent URLs or CDNs?
10. **If redirected**: Is an old `301/308` cached, is the new URI involved, is there a redirect loop, or did the method change?
11. **If proxy/CDN is in path**: Identify which cache layer served the response, and whether write requests traverse that layer.
12. **If connection errored**: Was an HTTP response received, or only timeout/TLS? Never confuse gateway `502/504` with origin application state.

### Common troubleshooting table

| Symptom | Likely root cause | How to inspect and fix |
|---|---|---|
| GET returns old copy despite origin update | Cache still fresh or invalidation missed CDN | Check TTL, `Age`, purge, and write request path |
| GET always hits origin | `no-store`, `no-cache`, stale/revalidation, or unsupported cache | Inspect response directives and cache hit/miss logs |
| Browser caches yet repeated cURL hits network | cURL lacks automatic browser cache | Distinguish browser cache from network/CDN cache |
| `304` yet client reports missing JSON | Client did not retain cached representation | Pair `304` with valid stored body or fetch full GET |
| `HEAD 200` mistaken as file downloaded | HEAD carries no response content | Do not parse body; read metadata only |
| POST has `max-age` yet cannot serve GET | Missing/mismatched `Content-Location` or not target's representation | Check the two special conditions and contract |
| PATCH returns `204` yet client expects cached new body | `204` has no body | Re-GET or have server return representation per contract |
| PUT response has `max-age` yet isn't cached | PUT responses are not cacheable | Use GET/HEAD with appropriate cache policy |
| OPTIONS preflight reused by browser | Confusing preflight cache with HTTP cache | Inspect `Access-Control-Max-Age` separately |
| English GET receives Vietnamese copy | Missing or ignored `Vary: Accept-Language` | Fix origin header/cache key |
| User B's GET receives User A's data | Shared cache stored personal representation | Fix auth, `private`/`no-store`, key, and CDN config |
| GET after creation still returns `404` | Negative caching of earlier `404` | Check TTL, purge/invalidation, and origin |
| `Range` download yields corrupted data | Combining partial responses from different versions | Check `206`, `Content-Range`, ETag/`If-Range` |
| Permanent redirect still points to old URL | `301/308` may be cached | Check redirect caching and migration policy |
| GET returns `504` with `only-if-cached` | No usable stored response exists | Find matching entry or remove `only-if-cached` constraint |
| DNS/TLS error labeled HTTP 500 | No HTTP response from server | Separate transport failures from HTTP statuses |

## 23. Self-check scenarios

**Question 1.** GET receives `Cache-Control: no-store`. Can you say "the GET method is not cacheable"?

*Answer:* No. GET has caching semantics, yet **that specific response** carries a directive forbidding storage, so caches must not store it per rules.

**Question 2.** A GET response has `Cache-Control: no-cache`. May a cache keep it on disk?

*Answer:* Yes, it may store it, yet must successfully revalidate before reusing it. `no-cache` is not synonymous with `no-store`.

**Question 3.** HEAD returns `200`, `Content-Length: 5242880`, and no body. Is anything broken?

*Answer:* No. `Content-Length` can describe the corresponding GET body; HEAD responses send no content. Caches must not substitute standalone HEAD metadata for a GET body.

**Question 4.** PUT returns `204` with `Cache-Control: max-age=600`. Can you cache the PUT response to serve GET for 10 minutes?

*Answer:* No. PUT responses are not cacheable under HTTP Semantics. A successful PUT also invalidates stale cached GET entries at the target URI.

**Question 5.** POST returns `200` with `Cache-Control: max-age=60` without `Content-Location`. Is that enough to reuse the response for GET?

*Answer:* Insufficient for POST's special exception. Explicit freshness and `Content-Location` equal to the target URI are required, alongside other caching rules.

**Question 6.** A POST response satisfies the special caching exception and is stored. Can it be used to skip a second identical POST?

*Answer:* No. The exception allows reusing the cached representation to answer **subsequent GET/HEAD requests**, not to answer repeated POSTs. POST is not idempotent by default.

**Question 7.** PATCH returns the new representation with `Content-Location` matching the target URI and explicit freshness. For which methods can a cache reuse that representation?

*Answer:* Subsequent GET or HEAD under RFC 5789/9111 conditions, never to satisfy another PATCH.

**Question 8.** OPTIONS is safe/idempotent. So can browser HTTP cache reuse OPTIONS responses thanks to `Access-Control-Max-Age`?

*Answer:* Not under standard HTTP response caching. `Access-Control-Max-Age` governs the **separate CORS preflight cache** per Fetch, without making OPTIONS cacheable under HTTP Semantics.

**Question 9.** GET receives `304 Not Modified`, with no body. Does the client need to re-download the entire JSON?

*Answer:* If a valid stored representation matching the validator exists, the stored body can be reused after updating metadata per rules; without a stored body, JSON cannot be constructed from `304`.

**Question 10.** A `GET /missing` response is `404 Not Found`. Can it be cached?

*Answer:* Possibly, depending on rules/status and cache policy. That is **negative caching**; consider TTL/invalidation if the resource is created later.

**Question 11.** Two GETs to the same URI carry different `Accept-Language` headers. Can the cache return the same body?

*Answer:* Only if the representation matches per `Vary` and representation-selection rules. If the server chooses content by language and sends `Vary: Accept-Language`, the cache must respect that condition.

**Question 12.** A PUT updating a product goes directly to origin, while GET is cached by a CDN. Does HTTP automatically tell every CDN worldwide to purge?

*Answer:* No. A cache can only self-invalidate from requests/responses it observes or via custom purge mechanisms. Design explicit coordination across cache layers.

**Question 13.** A response carries `Cache-Control: private, max-age=60`. May a shared CDN store it for multiple users?

*Answer:* Not under `private` rules; private caches may store it if other conditions hold. Personal data requires appropriate authorization policies.

**Question 14.** `GET /video` returns `206 Partial Content` for bytes 0–1023. Can those 1024 bytes be used to answer a full 8192-byte GET?

*Answer:* No. That is only a partial representation; storing/combining ranges must obey validator and partial-response rules.

**Question 15.** A client sends `GET` with `If-None-Match: "v12"` and origin returns `304`. Can you conclude the origin just updated business state?

*Answer:* No. That is read-method cache validation; `304` contains no new representation and requests no business update.

**Question 16.** Two GET requests to the same URI yield different responses by user permissions. Can you use `Cache-Control: public` with a URI-only cache key?

*Answer:* No: that risks leaking data. Enforce authorization, private/shared policies, and keys/variants matching the representation, or use `no-store`.

**Question 17.** A 301/308 response can be cached, and the API just changed the destination URL. Why do clients still hit the old URL?

*Answer:* Browsers/caches may keep permanent redirects per freshness/heuristics. Check redirect caching and migration policies.

**Question 18.** A GET fails TLS certificate validation before receiving an HTTP response. Can you call it `HTTP 500` and apply HTTP cache policies?

*Answer:* No. That is a security/connection failure prior to an HTTP response. There is no valid HTTP status for caching analysis.

## 24. Key takeaways

**"Cacheable" is not a simple toggle determined solely by method name.** GET and HEAD carry standard caching semantics; POST has an exception requiring **explicit freshness and `Content-Location` equal to target URI**, and PATCH has a similar condition under RFC 5789. **PUT, DELETE, OPTIONS, TRACE, and CONNECT do not have cacheable responses under HTTP Semantics**; OPTIONS preflight uses a **separate CORS cache**, not standard HTTP caching.

To tell whether a response can be served from cache, inspect **method + target URI + status + `Cache-Control` + `Age` + `ETag`/`Last-Modified` + `Vary` + permission rules**. A stored entry may be fresh, stale yet revalidatable, or barred from storage by `no-store`/`private` or other constraints. `304 Not Modified` carries no body yet enables reusing a stored representation; `404` and redirects also have cacheable cases.

When a successful unsafe request like POST/PUT/PATCH/DELETE executes, caches **that observe the request/response** must invalidate matching URIs per RFC 9111, though multi-tier CDNs and application caches often need explicit purges or synchronization. Never deduce cacheability from safety/idempotency; never treat caching as duplicate-submission protection for POST/PATCH; and never treat a cacheable GET response as permission to store or share personal data.

Across the client–server journey, caching weaves together **HTTP method semantics**, **response metadata**, **cache state**, **access control**, and **network topology**. Proper design cuts latency and bandwidth without compromising correctness or information security.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9.2.3 Methods and Caching](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.3): methods and response storage eligibility.
- [RFC 9110 — Section 9.3.1 GET](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.1), [Section 9.3.2 HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2), and [Section 9.3.3 POST](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3): GET/HEAD cacheability and POST's special conditions.
- [RFC 9110 — Section 9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4), [Section 9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5), and [Section 9.3.7 OPTIONS](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.7): non-cacheable responses and method semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): storage rules, freshness, revalidation, Age, Vary, shared caches, and invalidation.
- [RFC 9111 — Section 4.3 Validation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.3) and [Section 4.4 Invalidation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4): conditional GET/HEAD and unsafe-method invalidation.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): special caching conditions for PATCH responses.
- [RFC 7233 / RFC 9110 — Range Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-14): range/`206 Partial Content` and validators.
- [Fetch Standard — CORS-preflight cache](https://fetch.spec.whatwg.org/): `Access-Control-Max-Age` and browser's separate preflight cache.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): transports that do not alter HTTP caching semantics.
