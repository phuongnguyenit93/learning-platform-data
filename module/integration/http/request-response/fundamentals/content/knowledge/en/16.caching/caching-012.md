# Caching Error Responses, Redirects, and Authenticated Requests

An HTTP cache does not store only `200 OK` responses. Depending on the **method, status code, request headers, response headers, and cache state**, it can store and reuse certain error responses, redirects, or responses to requests carrying authentication credentials. If misconfigured, users may keep seeing "not found" even after data has been created, be redirected to an old address, or more seriously, receive another user's private content.

This lesson belongs to the **Caching** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Within the HTTP request-response journey through URL, method, status code, headers, body, protocol versions, and connections, this lesson focuses on how to read cache messages related to **error responses (negative caching)**, **redirects**, and **authenticated requests** so that clients, proxies/CDNs, and origin servers communicate with accurate semantics.

After this lesson, you should be able to distinguish **"can be stored"**, **"can be reused immediately"**, and **"safe to share"**; design cache policies for errors, redirects, and personalized content; and read a request-response sequence to explain why a user receives the data they currently see.

## 1. What Can a Cache Store?

Consider the request:

~~~http
GET /catalog/items/42 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

Depending on the resource state and server policy, the response may be `200`, `404`, `301`, `302`, or another code. Having a status **other than 200** does not automatically forbid a cache from storing the response.

However, three consecutive decisions must be distinguished:

1. **Is storage allowed?** Consider the method, status, directives such as `no-store` and `private`, authentication information, and other standard HTTP conditions.
2. **Is there a stored entry matching the current request?** Consider the URI, method, and representation selection factors, especially headers listed in `Vary`.
3. **Can the stored copy be reused right now?** Consider freshness lifetime, response age, revalidation requirements, and directives restricting the use of stale data.

For example, a cache may be **allowed to store** a `404` response for 30 seconds, then must revalidate or fetch a new response once that lifetime expires. A `301` redirect can be stored, but that **does not** mean the response at the target URL is also automatically stored. A personalized response may be stored in a browser's **private cache**, yet remain unsuitable for storage in a **shared cache**.

| Cache Type | Example | Who Can Reuse It? |
|---|---|---|
| **Private cache** | Browser's private cache | A single user or client context served by that cache |
| **Shared cache** | Proxy cache, CDN, shared reverse proxy | Multiple clients, but only for responses meeting sharing conditions |
| **Origin server** | Server holding the original resource | Decides content, status, and returned cache policy |

HTTP caching rules form the common baseline layer. A CDN may also have custom policies (for instance, never caching 5xx errors), so always inspect both the headers and the actual system configuration.

## 2. Caching Error Responses: Negative Caching

**Negative caching** is storing a response indicating that a resource does not exist, no longer exists, or an operation could not be completed at the time the response was received. It helps avoid repeatedly querying the origin for fruitless URLs; however, if retained too long, it can mask new changes.

### 2.1. Which Error Codes Can Be Cached by Default?

Certain status codes are defined by HTTP as **heuristically cacheable**: if other storage conditions are met and no explicit freshness policy is given, a cache *may* determine a freshness lifetime using an appropriate heuristic.

| Status | Basic Semantics | Heuristic Cacheability | Consequence to Remember |
|---|---|---|---|
| `404 Not Found` | No current representation found for the URL | Yes | A newly created URL may still receive cached stale `404` |
| `410 Gone` | Resource reported as permanently no longer available | Yes | Suitable for stably removed content, though TTL still matters |
| `405 Method Not Allowed` | Method not supported for that resource | Yes | Supported methods may change when the system is updated |
| `414 URI Too Long` | URI exceeds processing limit | Yes | Can avoid repeating invalid requests |
| `501 Not Implemented` | Server does not support the required functionality | Yes | After a server upgrade, old cache may hide new capabilities |
| `400 Bad Request` / `401 Unauthorized` / `403 Forbidden` | Malformed request, unauthenticated, or forbidden | Not heuristically cacheable by default | Do not treat these statuses as "automatically cacheable" |
| `500` / `502` / `503` / `504` | Server/gateway errors | Not heuristically cacheable by default | Avoid caching temporary outages for long periods |
| `429 Too Many Requests` | Rate limit | **Must not be stored per this status's specification** | `Retry-After` is not permission to cache a `429` response |

**"Heuristically cacheable" does not mean "always cached".** The cache must still evaluate request conditions, `Cache-Control`, Authorization constraints, cache policies, and expiration. For responses outside the heuristic set, storage is only possible when explicit permission is present and no other rule forbids it.

`404` does not assert that the resource will never exist. `410` implies the removal is likely more permanent, yet **both** can cause stale error responses if cached for too long.

### 2.2. Example: Short-Term 404 Caching

Suppose an API looks up a product that is about to be added to the system:

~~~http
GET /catalog/items/42 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

The origin returns:

~~~http
HTTP/1.1 404 Not Found
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=20
Content-Type: application/problem+json

{"title":"Item not found","status":404}
~~~

Assuming this is a public URL containing no sensitive data and the response satisfies caching conditions, a shared cache can hold the `404` copy while the response remains fresh. When someone else requests the same URL shortly afterward, the cache can return `404` **without querying the origin**.

At 10:00:05, an administrator creates item `42`. Another request at 10:00:10 **can still receive `404` from the cache**: creating data at the origin does not automatically notify every cache of the change.

Once the stored copy loses freshness, the cache must handle new requests according to revalidation policy or fetch a fresh response. If the origin returns `200 OK` then, the cache can replace it with the successful response.

**Meaning of `max-age=20`:** the response is allowed to be considered fresh during that lifetime, per HTTP's response age calculation. It is not a schedule promising when the origin will update data after 20 seconds. The `Age` header (if present) helps reveal how long the response has been held across the cache chain.

If the new item must appear immediately, the system can shorten the TTL, use `Cache-Control: no-cache` to require revalidation before use, or actively invalidate/purge the cache entry when data changes. Purging depends on the capabilities of the specific cache/CDN.

### 2.3. Temporary Errors and Responses That Should Not Be Kept Long

For overload or backend errors, semantics different from `404` should be considered. For example:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Service temporarily unavailable","status":503}
~~~

Here:

- `503` indicates the service is temporarily unavailable.
- `Retry-After: 30` suggests how long before the client retries; it is **not** cache freshness.
- `Cache-Control: no-store` instructs caches not to store this response.

Some 5xx statuses can be stored when eligible and granted an explicit cache policy, though that is usually a decision requiring careful thought. Do not apply "cache all responses" as a blanket rule for errors, especially for sensitive information or fast-changing systems.

**Distinguish caching an error response from serving a stale successful copy when the origin fails.** These are two different mechanisms:

- The cache returns a **stored `503` copy** if policy genuinely permits it.
- The cache returns a **stored but stale `200` copy** when the origin encounters an error, if a mechanism like `stale-if-error` is present and stale-serving conditions are satisfied.

Example policy on a successful response:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, stale-if-error=120
Content-Type: application/json

{"service":"catalog","items":128}
~~~

When the response becomes stale and the server errors, a cache **that supports** that directive may serve the stale successful response within the allowed window, provided no other directive or HTTP rule prevents it. Do not interpret `stale-if-error=120` as permission to store a `503` for 120 seconds.

## 3. Caching Redirects: Caching Redirect Addresses

HTTP redirects typically use 3xx statuses and the `Location` header:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /docs/getting-started
Cache-Control: public, max-age=86400

~~~

When a request arrives for the old URL, a cache can store the **redirect response of the source URL**. Next time, the cache can return the redirect without needing the origin for the old URL to respond again. The browser continues requesting the target URL if it follows redirects automatically.

**Caching a redirect does not mean caching the target URL's content.** The target URL has its own request-response and cache policy. For example, `/docs/intro` → `/docs/getting-started` might be a cached redirect, while the HTML response at the target URL must still have its freshness checked independently.

### 3.1. How Redirect Status Affects Cacheability

| Status | What Does the Redirect Mean? | Redirect Cacheability |
|---|---|---|
| `300 Multiple Choices` | Multiple choices exist for the resource | Can use heuristic if eligible |
| `301 Moved Permanently` | Resource moved permanently; user agents may update references to the new URL | Can use heuristic if eligible |
| `308 Permanent Redirect` | Permanent move, preserving request method and body when forwarding | Can use heuristic if eligible |
| `302 Found` | Temporarily use another URL | Typically requires explicit freshness to store |
| `307 Temporary Redirect` | Temporary redirect, preserving request method and body when forwarding | Typically requires explicit freshness to store |
| `303 See Other` | Directs client to another resource to retrieve result, usually using `GET` | Not by default; only stored when method and explicit cache directives allow |
| `304 Not Modified` | Indicates GET/HEAD conditional request allows reusing stored response | **Not a redirect to `Location`**; used to update an existing stored response |

For `301` and `308`, **"permanent" describes the redirect semantics**, not a guarantee that every cache stores it forever. `Cache-Control` headers, browser/CDN policies, and revalidation still affect reuse duration.

### 3.2. Example: Cached Permanent Redirect

Initial request:

~~~http
GET /docs/intro HTTP/1.1
Host: docs.example.test
~~~

Response:

~~~http
HTTP/1.1 301 Moved Permanently
Date: Sun, 29 Nov 2026 10:00:00 GMT
Location: /docs/getting-started
Cache-Control: public, max-age=86400
Content-Length: 0

~~~

The client can follow up with the request:

~~~http
GET /docs/getting-started HTTP/1.1
Host: docs.example.test
~~~

The origin for the target URL responds:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: text/html

<!doctype html><title>Getting started</title><h1>Welcome</h1>
~~~

The two responses form **two separate cache entries**:

- At `/docs/intro`: `301` response with `Location`, lifetime 86400 seconds.
- At `/docs/getting-started`: `200` response and HTML content, lifetime 300 seconds.

If the `Location` of `/docs/intro` is changed just one minute later, a cache still holding a fresh `301` response may continue pointing clients to the old destination. Therefore, before deploying a permanent redirect, make sure the mapping is relatively stable; if it might change quickly, set an appropriate cache duration and have an invalidation plan.

### 3.3. Example: Temporary Redirect

A promotion campaign page points to the current introductory article:

~~~http
GET /promotions/current HTTP/1.1
Host: shop.example.test
~~~

~~~http
HTTP/1.1 302 Found
Location: /promotions/november
Cache-Control: public, max-age=30
Content-Length: 0

~~~

The `302` response has **explicit freshness**, so a compliant cache can reuse the redirect briefly. If the target URL changes next month, the short lifetime reduces how long users are sent to the old promotion.

If the server does not specify explicit freshness for `302`, do not assume every cache is allowed to apply heuristics like `301`. Similarly, with `307`, provide an explicit policy if caching the redirect is intended.

**Method relation:** `307` and `308` forbid user agents from arbitrarily changing the method when redirecting; `301`/`302` have historical rules allowing some clients to switch `POST` to `GET`. How the method is preserved or changed when following a redirect is a **separate** issue from whether the redirect response itself is cached.

### 3.4. Login-State-Dependent Redirects Can Cause Incorrect State

Suppose endpoint `/account` redirects unauthenticated users to `/login`:

~~~http
HTTP/1.1 302 Found
Location: /login
Cache-Control: private, no-store
Content-Length: 0

~~~

This redirect depends on login state and can change as soon as the user signs in. Public policies or long TTLs should not be attached to such responses. If stored and reused improperly, browsers or proxies could send signed-in users back to the login page or expose access behavior.

## 4. Authenticated Requests with Authorization: Special Shared Cache Rules

Consider a request containing credentials:

~~~http
GET /account/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer example-token
Accept: application/json
~~~

The `Authorization` header has special meaning for **shared caches**. Under HTTP caching rules, a shared cache **must not reuse a stored response for a request containing `Authorization`**, unless the response includes a directive allowing shared-cache usage and the cache complies with that directive's conditions.

Response directives that can open the door to shared caching in this case include:

- `public`;
- `s-maxage`;
- `must-revalidate`.

Having one of these directives **does not** mean a personal response is safe to share with everyone. The server and infrastructure must still properly design data scope, cache keys, variant selection, and other constraints. In particular, `must-revalidate` requires successful revalidation before reusing a stale copy; it is not a "public data" label.

### 4.1. Personal Responses: Use private or no-store

For a profile containing private data, a controllable choice is:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"displayName":"An","email":"an@example.test"}
~~~

- `private` instructs shared caches not to store this response; a private cache may store it if no other constraint prevents it.
- `no-store` instructs HTTP-compliant caches **not to store** the request/response.
- Combining both makes the storage restriction intent explicit, even though `no-store` is already the primary directive preventing storage.

If a low-sensitivity personal page intentionally allows browser caching for a very short duration, the server can consider `Cache-Control: private, max-age=30`. Then a private cache may reuse it while fresh, while shared caches must not store it.

**Choose policy according to sensitivity.** Payment data, identity profiles, tokens, or access-permission info should generally avoid storage via `no-store`. This is cache control, not a replacement for HTTPS, authentication, and authorization.

### 4.2. A Response to an Authenticated Request Can Still Be a Public Resource

Not every request carrying a token requires an account-specific body. A public endpoint might receive `Authorization` yet return identical content for everyone:

~~~http
GET /public/manuals/http HTTP/1.1
Host: api.example.test
Authorization: Bearer example-token
~~~

If the server genuinely guarantees the response is independent of caller identity and contains no personal metadata, it can **explicitly** allow shared caches to store it:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Content-Type: text/plain

HTTP manual - public edition
~~~

Here `public` is an explicit directive that can allow shared caches to reuse the response even though the original request contained `Authorization`, provided other caching conditions are met. However, verify carefully: are the content, status, redirects, and response headers genuinely identical for everyone? If unsure, do not mark the response `public`.

In designs that use authentication yet want to cache public data broadly, it is usually easier to operate if **public resource endpoints are separated** from endpoints returning user-specific data.

## 5. Sessions via Cookie and Set-Cookie

Not all login systems use the `Authorization` header. Many websites transmit sessions using cookies:

~~~http
GET /account/profile HTTP/1.1
Host: web.example.test
Cookie: session=example-session
~~~

An easy misconception is that **`Cookie` in the request or `Set-Cookie` in the response does not automatically trigger the same shared-cache restriction rules as `Authorization`**. Simply seeing these two headers is not enough to assert that the response cannot be cached under the HTTP standard.

Therefore, if a response varies per user session, the origin must issue an appropriate policy:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: text/html
Set-Cookie: session=renewed-example; Secure; HttpOnly; SameSite=Lax

<!doctype html><title>My account</title><h1>Welcome back</h1>
~~~

`Set-Cookie` does not replace `Cache-Control`. And `Vary: Cookie` only adds variant selection conditions—it is **not a complete security barrier**: it does not automatically forbid shared caches from storing responses, and caching by the full Cookie header typically lowers efficiency while increasing complexity and operational risk.

If a Cookie-bearing request only returns public content, consider separating the route, eliminating personalization, and setting a controlled `public` policy. For HTML or JSON that actually differs by user, `private` or `no-store` is much clearer.

## 6. Coordinating Cache-Control, Vary, and Validators

Cache directives should be read **together**, rather than isolating a single header to draw conclusions.

| Header / Directive | Direct Effect | Common Misconception |
|---|---|---|
| `Cache-Control: max-age=60` | Sets the response's freshness lifetime | Assuming the cache must contact the origin before every request |
| `Cache-Control: s-maxage=60` | Sets freshness for shared caches, and is also a directive that can allow shared caches to use responses to requests containing Authorization | Using it for personal data just to make the CDN faster |
| `Cache-Control: public` | Allows shared caches to store in cases that would normally require an explicit directive, if other conditions are met | Assuming `public` creates a TTL by itself or makes personal data safe |
| `Cache-Control: private` | Restricts storage to private caches | Assuming `private` means "cannot be stored anywhere" |
| `Cache-Control: no-store` | Instructs caches not to store the request/response | Confusing with `no-cache` |
| `Cache-Control: no-cache` | May store, but must revalidate successfully before reuse | Mistaking it for an absolute ban on storage |
| `Cache-Control: must-revalidate` | Prohibits reusing a stale response without successful validation; also has special effects with Authorization requests | Assuming it permits using arbitrary stale data when disconnected |
| `Vary: Accept-Language` | Distinguishes stored entries by language negotiation header | Assuming one URL has only a single response for all clients |
| `ETag` / `Last-Modified` | Validators used for conditional requests during revalidation | Assuming merely having a validator makes a response always cacheable or always fresh |
| `Retry-After` | Advises when to retry or redirect next, depending on status | Confusing with cache TTL/freshness |

### Cache Keys and User-Specific Variants

Two requests to the same URL cannot necessarily reuse the same stored response. For example, if `GET /help` returns content according to `Accept-Language`, the server should express the variation with the corresponding `Vary`. Conversely, if content depends on user ID, access rights, or Cookie, relying on a shared URL-only cache key can leak data.

**Design rule:** Determine first whether a response depends on identity, session, locale, or permissions. Only then choose cache scope, cache key/`Vary`, TTL, and validators. A validator only identifies the version of a matching representation; it does not solve authorization.

## 7. Three Request-Response Journeys to Understand

### 7.1. A Cached 404 Becoming Outdated

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Shared cache
    participant O as Origin
    C->>K: GET /catalog/items/42
    K->>O: GET /catalog/items/42
    O-->>K: 404 + Cache-Control: public, max-age=20
    K-->>C: 404
    Note over O: Item 42 is created afterward
    C->>K: GET /catalog/items/42 while 404 is fresh
    K-->>C: 404 from cache
    Note over K: Freshness lifetime expires
    C->>K: GET /catalog/items/42
    K->>O: GET /catalog/items/42
    O-->>K: 200 OK + new body
    K-->>C: 200 OK
~~~

Key takeaway: changing data at the origin **does not automatically** invalidate negative caches across all layers.

### 7.2. A Redirect with a Different Lifetime from the Target Page

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /docs/intro
    K->>O: GET /docs/intro
    O-->>K: 301 Location: /docs/start; max-age=86400
    K-->>C: 301
    C->>K: GET /docs/start
    K->>O: GET /docs/start
    O-->>K: 200 + HTML; max-age=300
    K-->>C: 200 + HTML
    Note over K: Redirect and HTML are two separate stored entries
~~~

Key takeaway: the redirect's cache duration does not govern the target URL's cache duration.

### 7.3. A Personalized Response Through a Shared Cache

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant K as Shared cache
    participant O as Origin
    A->>K: GET /account/profile + Authorization
    K->>O: GET /account/profile + Authorization
    O-->>K: 200 + personal data + private, no-store
    K-->>A: 200 + personal data
    Note over K: Do not store this response
~~~

Key takeaway: when content is personal, serving speed must never be traded against the possibility of another client receiving the previous user's body or metadata.

## 8. Operational Troubleshooting Guide

When encountering "why still `404`?", "why still redirecting to the old URL?", or "why is the CDN returning the wrong content?", inspect in this sequence:

1. **Actual request:** Record URI, method, `Authorization`, `Cookie`, and representation-selecting headers (avoid leaking real tokens/sessions into shared logs).
2. **Status and response headers:** Identify `Cache-Control`, `Expires`, `Age`, `Vary`, `Location`, `ETag`, and `Last-Modified` if present.
3. **Responding layer:** Distinguish browser, service worker, reverse proxy, CDN, and origin. Rely on logs and observable diagnostics of each infrastructure layer; do not assume a custom vendor header is a universal standard.
4. **Freshness and revalidation:** Is the response still fresh? Does `no-cache`/`must-revalidate` require revalidation? Did any request actually reach the origin?
5. **Sharing scope:** Does the response contain user-specific data? Is a shared cache permitted to store and reuse it? Are variants via `Vary`/cache key configured properly?
6. **System changes:** If the origin just created a resource or updated `Location`, which cache might still hold an old `404`/`301`, and does that cache have an invalidation mechanism?

Example commands to test an illustrative endpoint:

~~~bash
curl -i https://api.example.test/catalog/items/42
curl -i -H 'Cache-Control: no-cache' https://api.example.test/catalog/items/42
curl -i -L https://docs.example.test/docs/intro
~~~

- `-i` displays response headers along with the body.
- `-L` instructs curl to follow redirects; to see each redirect step, observe the status/header blocks in the output.
- The request header `Cache-Control: no-cache` asks caches to perform revalidation per HTTP semantics before using a stored response.

**Tooling note:** Standard `curl` does not maintain an HTTP response cache like a browser. Two identical `curl` commands only demonstrate caching behavior if the traffic passes through an actual caching layer. `example.test` above is only an example address, not a real server to access.

### Scenario Matrix for Self-Analysis

| Scenario | Reasonable Conclusion |
|---|---|
| `GET /missing` receives `404` and `Cache-Control: public, max-age=30` | Shared caches can store and reuse the `404` copy while fresh if conditions are met |
| `GET /old` receives `301` without explicit freshness | Can be heuristically cached if other conditions are met |
| `GET /offer` receives `302` without explicit freshness | Not heuristically cached by default like `301` |
| `GET /account` with `Authorization`, response `Cache-Control: private, no-store` | Must not store this response in HTTP-compliant caches |
| `GET /public/manual` with `Authorization`, response `Cache-Control: public, max-age=600` | Shared cache *may* use it if the body is genuinely public and other rules are satisfied |
| `GET /account` with Cookie, response has `Set-Cookie` but lacks restrictive policy | Do not assume Cookie/Set-Cookie automatically forbids shared caching |
| `503 Retry-After: 30` | Retry-After does not mean "cache 503 for 30 seconds" |
| `429 Retry-After: 60` | Must not store a `429` response, even with Retry-After |

## 9. Self-Check

**Question 1.** An API returns `404` with `Cache-Control: max-age=300`. Two minutes later, the record is created at the origin, yet the client still sees `404`. Is this necessarily an application bug?

**Hint:** Not necessarily. A cache may still hold a fresh `404` response. Identify the caching layer, lifetime, and invalidation strategy.

**Question 2.** A browser has cached `301 /old → /new` for one day, while the HTML at `/new` has `max-age=60`. After two minutes, can the new HTML be reloaded while the redirect still comes from the cache?

**Answer:** Yes. The two responses at the two URLs have separate cache policies.

**Question 3.** An API using `Authorization` returns user A's data and wants the CDN to serve all requests to go faster. Is merely adding `Cache-Control: public` safe enough?

**Answer:** No. That directive can enable shared-cache usage, causing a data leak if the representation depends on the user. Keep `private`/`no-store` or redesign it into a genuinely public resource.

**Question 4.** A server returns `503` with `Retry-After: 60`. Should the CDN interpret that as `Cache-Control: max-age=60`?

**Answer:** No. `Retry-After` indicates when to retry; it does not replace caching directives.

**Question 5.** Does `Vary: Cookie` guarantee that a page containing account data will never leak through a shared cache?

**Answer:** No. `Vary` helps distinguish variants—it is neither a ban on caching nor proof of safe authorization. Use proper cache policies and verify actual cache keys.

## 10. Key Takeaways and Standard References

- Error responses like `404`/`410` **can be cached**, so avoid overly long TTLs if resources may appear or change quickly.
- `301`/`308` redirects can be stored heuristically; `302`/`307` generally require explicit freshness. **The redirect response and the target URL response are two distinct cache entries.**
- Shared caches must handle responses to requests with `Authorization` specially. Certain directives may permit storage, but the server must ensure the response is genuinely safe to share.
- `Cookie`/`Set-Cookie` **do not automatically replace** `private` or `no-store`. For sensitive personal data, a no-store policy is the safest and easiest choice to control.
- `Retry-After` is not a TTL, and serving a stale `200` via `stale-if-error` is different from caching a `503` response.

Standard references: [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (status codes, redirects, conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cacheability, heuristic freshness, Authorization, shared/private caches); [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585) (`429 Too Many Requests` status and non-caching rule).
