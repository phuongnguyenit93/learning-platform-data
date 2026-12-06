# Cacheability by Method, Status, and Header

## 1. Lesson Objectives and Context

In the **INTEGRATION_API_REST** module, REST API design must combine clear resources, URIs, HTTP methods, status codes, and data contracts. **Caching** is an essential part of that contract: whether a response can be stored and reused depends **simultaneously** on the request method, response status, headers, authentication context, and the behavior of the caching component.

Suppose a retail service has three endpoints:

- **GET /api/v1/products/p-101** returns public product details that change infrequently;
- **GET /api/v1/me/orders** returns private orders of the logged-in user;
- **POST /api/v1/orders** creates a new order and mutates system state.

If you only look for **HTTP 200** and cache every response, the system could return user A's orders to user B. If you cache too little, every catalog view queries the database. If you cache too long, users may see outdated prices or stock availability.

**Goal:** choose a caching policy that conforms to HTTP semantics while meeting freshness, security, and system cost requirements.

After this lesson, you will be able to:

1. Explain **cacheable**, **storable**, **fresh**, **stale**, **revalidation**, and **invalidation**.
2. Analyze cacheability across **GET, HEAD, POST, PUT, PATCH, DELETE**, and other methods.
3. Distinguish HTTP status codes that can be **heuristically cached** from those requiring explicit guidance.
4. Properly use **Cache-Control**, **Expires**, **ETag**, **Last-Modified**, **If-None-Match**, **Vary**, **Age**, and **Date**.
5. Design policies for public caches, private browser caches, CDNs, personal data, and requests with **Authorization**.
6. Understand the role of **304 Not Modified** and how caches react to write operations.
7. Configure responses using Java/Spring Boot, document them in OpenAPI, and test through proxies/CDNs.

**Scope:** focuses on **HTTP caching** at clients, browsers, proxies, and CDNs. In-application caches (such as Redis or Spring Cache) can follow different developer-defined rules; never assume HTTP headers automatically configure all internal cache tiers.

## 2. Three Questions to Answer Before Using a Cache

An HTTP cache typically needs to decide:

**1. May this response be stored?** This depends on method properties, status code, Cache-Control directives, Authorization, and cache rules.

**2. Can the stored response be reused for a new request?** Look at the cache key (URI, method, dimensions declared via Vary), freshness, and reuse conditions.

**3. If stale, how should it be handled?** A conditional request can be sent to the origin to **revalidate**, receive **304 Not Modified**, or fetch a new representation. Some conditional stale mechanisms allow temporary reuse, though not always permitted.

~~~mermaid
flowchart TD
    A[Client sends HTTP request] --> B{Cache has matching response?}
    B -- No --> C[Forward to origin]
    B -- Yes --> D{Allowed to reuse and still fresh?}
    D -- Yes --> E[Return cached response]
    D -- No --> F{Can revalidate?}
    F -- No --> C
    F -- Yes --> G[Conditional request to origin]
    G --> H{304 Not Modified?}
    H -- Yes --> I[Update cache metadata]
    I --> E
    H -- No --> J[Receive new response per HTTP rules]
    J --> K[Evaluate if storable?]
    C --> K
    K --> L[Return response to client]
~~~

The diagram depicts the **common flow** and does not cover every HTTP caching exception (e.g., stale-while-revalidate, stale-if-error, range responses, client cache directives).

### 2.1. Distinguishing Five Concepts

| Term | Meaning | Common Confusion |
| --- | --- | --- |
| **Storable** | Cache is permitted to store the response | Being storable **does not mean** it may be reused immediately |
| **Fresh** | Response is still within its freshness lifetime per caching rules | Does not guarantee origin data has not changed at all |
| **Stale** | Freshness lifetime has expired | Does not mean reuse is unconditionally forbidden; depends on directives and context |
| **Revalidation** | Asking the origin whether the stored representation is still valid | Can return **304** instead of re-downloading the full body |
| **Invalidation** | Marking or removing stored responses when an event makes them untrustworthy | Does not mean data was deleted from the DB |

When reading a **Cache-Control: max-age=60** header, interpret it accurately: the cache may treat the representation as fresh for a **60-second** lifetime, subject to other conditions; it is not an origin guarantee that data is strictly immutable for 60 seconds.

## 3. Cacheability by HTTP Method

The method is the first layer of conditions. This table covers **standard semantics**, not a guarantee that every commercial cache implements all of them.

| Method | Meaning | Cacheability | Key Notes |
| --- | --- | --- | --- |
| **GET** | Retrieve a resource representation | **Cacheable** under HTTP rules | Most common case; still depends on status, headers, auth, and cache key |
| **HEAD** | Retrieve metadata like GET, with no response content | **Cacheable**; HEAD metadata can update or invalidate stored GETs | Do not use HEAD as a JSON copy of GET |
| **POST** | Request target resource to process content | **Possible under special conditions**, not by default | RFC 9110 mentions explicit freshness and **Content-Location** equal to target URI; real-world support is limited |
| **PUT** | Create/replace target resource state | PUT response **not cacheable** | Success can invalidate related stored representations |
| **DELETE** | Remove current association of target resource | DELETE response **not cacheable** | Success can invalidate the target URI |
| **PATCH** | Apply partial modifications | Per RFC 5789, PATCH responses can be cached under special conditions; **not common behavior** | PATCH also requires invalidation management |
| **OPTIONS** | Query communication options | OPTIONS response **not cacheable** per HTTP semantics | CORS preflight has a separate browser cache mechanism, distinct from HTTP response caching |
| **TRACE** | HTTP loop-back diagnostic | TRACE response not cacheable | Typically disabled on public APIs for security reasons |

### 3.1. GET Does Not Mean Every Result Is Cacheable

The two GET requests below share the same method but have entirely different policies:

~~~http
GET /api/v1/products/p-101 HTTP/1.1
Host: api.example.test
~~~

~~~http
GET /api/v1/me/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

Public catalog GETs can use **public, max-age** and a CDN. Private order GETs need **private/no-store**, or a strict private policy ensuring personal data is not stored in shared caches.

The HTTP method **does not express access control**. "GET is safe" and "GET is cacheable" do not mean "GET is public".

### 3.2. POST Can Be Cached, But Is Not the Default Path

Under RFC 9110, a POST response may be eligible for caching when it has **explicit freshness information** and a **Content-Location** matching the POST target URI. The stored response can then be reused for subsequent **GET/HEAD** requests to that target URI under defined conditions.

~~~http
POST /api/v1/reports/preview HTTP/1.1
Content-Type: application/json

{"period":"2026-10"}
~~~

~~~http
HTTP/1.1 200 OK
Content-Location: /api/v1/reports/preview
Cache-Control: max-age=60
Content-Type: application/json

{"summary":"..."}
~~~

**Do not infer** that simply adding max-age makes all POSTs cached, or that a CDN automatically knows to key by request body. Real-world support for POST caching is very limited; if a preview response should be widely shared, it is usually better to create a **resource with a stable URI** and allow GETs to that resource when business logic permits.

**Never make order-creation POSTs cacheable just to reduce load.** Idempotency and duplicate-order prevention must be solved through business contracts/Idempotency-Keys, not HTTP caching.

### 3.3. PATCH Is a Conditional Exception

RFC 5789 describes the possibility of caching a PATCH response when it carries explicit freshness and **Content-Location matches the request URI**. Even so, the caching ecosystem primarily optimizes GET/HEAD. For everyday APIs, design PATCH as a state-mutating operation requiring **invalidation/revalidation**, rather than assuming PATCH responses are cached or automatically replace old GET entries.

## 4. Cacheability by HTTP Status

After the method, the status code and cache directives decide further. **Certain status codes allow heuristic caching under the standard**, meaning a cache may estimate freshness time when explicit freshness is absent, provided other storage conditions are met. This **does not mean** every response with that status is always cached.

### 4.1. Status Codes Eligible for Heuristic Caching

Under current HTTP semantics, status codes commonly listed as **heuristically cacheable**, unless forbidden by method or other rules, include:

| Status | Meaning | Design Implication |
| --- | --- | --- |
| **200 OK** | Success, typically with a representation | GET 200 is the most common candidate for caching |
| **203 Non-Authoritative Information** | Representation transformed by an intermediary | Cacheable under rules; must understand data provenance |
| **204 No Content** | Success with no response content | Heuristically cacheable in valid contexts, though with no body |
| **206 Partial Content** | Partial representation due to Range | Caches must support ranges and valid conditions |
| **300 Multiple Choices** | Multiple representation choices exist | Cacheable when conditions are satisfied |
| **301 Moved Permanently** | Long-term redirect | Requires caution when changing URIs |
| **308 Permanent Redirect** | Long-term redirect, preserves method | Requires caution when changing URLs |
| **404 Not Found** | Resource not found | **Negative caching** may retain 404 for a period |
| **405 Method Not Allowed** | Method not supported | Heuristically cacheable when conditions are met |
| **410 Gone** | Resource considered permanently gone | Gone state can be cached |
| **414 URI Too Long** | URI exceeds length limit | Heuristically cacheable under applicable conditions |
| **501 Not Implemented** | Server does not support functionality/method | Heuristically cacheable |

This is a list of **heuristic eligibility by status**, not a rule that "404 responses are always stored for 10 minutes" or "DELETE 204 is cached": **DELETE responses are not cacheable under method semantics**, even though status 204 appears in the table above.

### 4.2. Status Codes That Should Not Be Cached by Default

| Status | Handling Approach |
| --- | --- |
| **201 Created** | Not a default heuristic status; evaluate method semantics and explicit policy, do not treat as GET-cacheable |
| **302 Found / 307 Temporary Redirect** | Cache only with valid explicit freshness or specific rules; do not assume temporary redirects persist long |
| **304 Not Modified** | Used to **revalidate/update metadata** of an existing stored response, not a standalone JSON resource |
| **401 Unauthorized** | Usually authentication-related error; avoid sharing, preserve WWW-Authenticate header |
| **403 Forbidden** | May disclose permission details; use a conservative cache policy |
| **409 Conflict / 412 Precondition Failed** | Tied to current state/version, usually undesirable to store long |
| **429 Too Many Requests** | Not heuristically cached by default; may include Retry-After for the client |
| **500 Internal Server Error** | Not heuristically cached by default; avoid having CDNs retain errors instead of serving fresh data |
| **502 / 503 / 504** | Proxy/service errors, not heuristically cached by default; consider conditional stale-if-error |

**Warning:** a status not being in the heuristic list does not automatically prove a response is "never storable". Explicit policies, methods, and semantics can create special cases. When designing an API, declare **explicit policies** rather than guessing cache defaults.

### 4.3. 404 and Negative Caching

For example, a client calls:

~~~http
GET /api/v1/products/p-new HTTP/1.1
~~~

The server returns 404 because the product is not yet published. Shortly afterward the product is created, yet browsers/CDNs may continue returning the **stale 404** if they stored that response per policy or heuristic freshness.

For URIs likely to be created soon, decide explicitly:

~~~http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
~~~

Or use a very short negative TTL if business requirements allow and no personal data is involved. Do not let implicit, long-lived negative caching make onboarding, creation, or resource recovery look like failures.

## 5. Cache-Control: The Most Important Control Tool

**Cache-Control** can appear on both **responses** and **requests**. Directives have different meanings; never treat terms like "no-cache", "no-store", and "private" as synonyms.

### 5.1. Key Response Directives

| Directive | Meaning | Use Case |
| --- | --- | --- |
| **max-age=N** | Freshness lifetime of at most N seconds from HTTP age origin | Slowly changing catalogs |
| **s-maxage=N** | Freshness for **shared caches**, overrides max-age at shared caches | CDN needing different TTL than browser |
| **public** | Allows shared caches to store response in directive-permitted cases, if other conditions hold | Public resources |
| **private** | Shared caches must not store response; private caches may store if no other restriction applies | Private dashboards if browser caching is acceptable |
| **no-cache** | May store, but **must not reuse without successful revalidation** | Content needing confirmation before each reuse |
| **no-store** | Caches must not store the corresponding request/response per directive | Tokens, financial data, sensitive profiles |
| **must-revalidate** | When stale, must not reuse without successful revalidation | Data where serving stale copies offline must be prevented |
| **proxy-revalidate** | Similar to must-revalidate, but applies to shared caches | Shared cache rules |
| **immutable** | While fresh, clients need not revalidate merely on normal reloads | Hashed asset files |
| **stale-while-revalidate=N** | Allows a window to serve stale content while revalidating asynchronously | Catalogs tolerant of brief staleness |
| **stale-if-error=N** | Allows serving stale content within limits upon eligible errors | Public data prioritizing availability |

**Especially important:**

- **no-cache ≠ no-store**. no-cache **allows storing**, but requires validation before reuse.
- **private ≠ no-store**. private allows private caches to store, while blocking shared caches.
- **max-age=0** generally makes a response immediately stale, but is not equivalent to forbidding storage.
- **public** does not mean bypassing API access control; enabling shared caching must be intentional.
- **must-revalidate** does not "clear the cache"; it restricts reuse once stale.

### 5.2. Examples of Clear Policies

**Public catalog:**

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
ETag: "product-p101-v9"
Content-Type: application/json

{"id":"p-101","name":"Bình giữ nhiệt"}
~~~

Browsers can use 60-second freshness; shared caches can use 300-second freshness, subject to remaining conditions. You must accept that data may be stale for that window or proactively purge when prices change.

**Sensitive private profile:**

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"userId":"u-17","email":"user@example.test"}
~~~

Shared caches must not store it; no-store also prevents private HTTP caches from storing the response. This does not automatically stop applications or logging systems from storing data; those layers require separate policies.

**Want to store but validate every time:**

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "settings-v12"
Content-Type: application/json

{"theme":"dark"}
~~~

Private caches can keep the representation and send a conditional request before reusing it.

**Hash-versioned assets:**

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: application/javascript

// Asset content already includes a hash in the filename
~~~

Use URIs like `/assets/app.8f13c0.js`; when content changes, generate a new URL. Do not apply very long TTLs to an unchanging URL whose content changes frequently.

### 5.3. Other Related Headers

| Header | Role |
| --- | --- |
| **Expires** | Calendar expiration time for freshness; Cache-Control max-age/s-maxage generally take precedence when present |
| **Date** | Time the origin generated the response; contributes to age calculation |
| **Age** | Estimated age of the response in seconds when passing through caches |
| **ETag** | Validator for a representation |
| **Last-Modified** | Validator based on modification timestamp |
| **Vary** | Request header fields affecting representation selection |
| **Content-Location** | Indicates a URI related to the representation; important in cases like POST caching |
| **Location** | Location of a new/redirected resource; not synonymous with Content-Location |
| **Warning** | Historical warnings; should not be relied on as a modern caching mechanism |
| **Pragma: no-cache** | HTTP/1.0 compatibility in requests; does not replace modern Cache-Control |

The presence of **Set-Cookie** in a response is not automatically an absolute "forbid caching" command under all HTTP rules. Personal data must be protected via **Cache-Control and permission/cache-key design**, not by relying solely on Set-Cookie.

## 6. Calculating Freshness and the Role of Age

A response has:

~~~http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
Age: 40
~~~

When received from an intermediary with **Age: 40**, the response already has an estimated age of around 40 seconds. All else equal, it has only about **20 seconds** of freshness remaining in the 60-second window, rather than restarting 60 fresh seconds when the client receives it.

HTTP defines a **current_age** algorithm more complex than simple subtraction (accounting for Date, Age, network delay, and resident time). Key point: **Age is not reset to 0 simply because a response just passed through another cache**.

When freshness expires, a cache can:

- **Revalidate** using ETag/Last-Modified;
- fetch a fresh 200 from the origin;
- in permitted situations, serve stale within bounds;
- refuse to serve stale if constrained by directives like must-revalidate when conditions are unmet.

### 6.1. What Are the Risks of Heuristic Freshness?

Not every response with a cacheable status includes max-age/Expires. A cache may apply heuristic freshness under permitted rules, sometimes based on Last-Modified.

For business APIs, **declare freshness explicitly** for cacheable resources. Do not hope that browsers, CDNs, and proxies happen to pick the same heuristic.

## 7. Conditional GET and 304 Not Modified

A cache holds a GET representation with an ETag:

~~~http
GET /api/v1/products/p-101 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
ETag: "product-p101-v9"
Cache-Control: public, max-age=60
Content-Type: application/json

{"id":"p-101","name":"Bình giữ nhiệt","price":199000}
~~~

When the cache needs to revalidate, it can send:

~~~http
GET /api/v1/products/p-101 HTTP/1.1
If-None-Match: "product-p101-v9"
~~~

If the representation still matches, the origin returns:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-p101-v9"
Cache-Control: public, max-age=60
Date: Wed, 18 Nov 2026 10:01:00 GMT
~~~

**304 has no resource response content.** The cache uses the response metadata to update the stored 200 entry and can serve that body again per the rules. If the data changed, the origin returns **200** with the new representation and a new ETag.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP cache
    participant O as Origin
    C->>K: GET /products/p-101
    K->>O: GET /products/p-101
    O-->>K: 200 + body + ETag "v9"
    K-->>C: 200 + body
    Note over K: Stored copy freshness expires
    C->>K: GET /products/p-101
    K->>O: GET + If-None-Match "v9"
    O-->>K: 304 Not Modified
    K-->>C: 200 + body from cache (revalidated)
~~~

When a client sends a conditional GET itself without a cached body to use, **the client may receive 304 directly**. When a cache holds the body and revalidates on behalf of the client, the client typically receives the representation served from cache. Distinguish these roles carefully.

### 7.1. Strong ETag, Weak ETag, and Last-Modified

- **Strong ETag** like **"v9"** is used when strict distinction between byte representations is needed.
- **Weak ETag** like **W/"v9"** may suit cache validation when two representations are semantically equivalent.
- **If-None-Match** uses weak comparison for GET/HEAD validation under HTTP, so weak validators can be matched.
- **If-Match** uses strong comparison for write preconditions, such as preventing lost updates on PUT/DELETE.
- **Last-Modified / If-Modified-Since** uses timestamps; precision may be insufficient if multiple updates occur within one second or timestamps do not accurately reflect the source.

When both **If-None-Match** and **If-Modified-Since** are present, the server must follow HTTP precedence rules; **If-None-Match takes precedence**. Do not invent custom "match either one" logic that breaks HTTP semantics.

**ETag must match the representation**; if an endpoint varies by language, encoding, or permissions, validators and **Vary** must align with those variants. Never reuse the same ETag for two different bodies that a client could mistake for a single valid representation.

### 7.2. Authorization Must Be Checked Before Returning 304

A GET with **If-None-Match** is not a shortcut to bypass authentication/authorization. For private resources, the server must verify the caller **has permission to access the current representation** before deciding to return 304.

If a user's permission is revoked, responding solely on an old ETag can allow caches/clients to continue holding unauthorized data. Combine **Cache-Control, revalidation, revocation policies, and cache invalidation mechanisms**.

## 8. Vary and Cache Keys: Same URI Does Not Guarantee Same Representation

A typical cache distinguishes responses by method, URI, and the header fields listed in **Vary**.

Example of a documentation endpoint supporting Vietnamese and English:

~~~http
GET /api/v1/articles/a-1 HTTP/1.1
Accept-Language: vi
~~~

~~~http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: public, max-age=120
Content-Language: vi
Content-Type: application/json

{"title":"Tổng quan API"}
~~~

If another client sends **Accept-Language: en**, the cache must not serve a Vietnamese variant when it does not fit representation selection.

Common Vary values:

| Vary | Why Needed |
| --- | --- |
| **Accept-Encoding** | gzip, br, or uncompressed representations differ |
| **Accept-Language** | Representations differ by language |
| **Accept** | JSON, XML, or other media types |
| **Origin** | May be needed if the server returns different CORS policies per Origin; must be configured properly |

**Vary: \*** signals that a stored response cannot be used to satisfy subsequent requests under normal matching rules.

### 8.1. Vary Is Not an Authorization Mechanism

Setting only:

~~~http
Vary: Authorization
Cache-Control: public, max-age=300
~~~

should not be treated as sufficient to protect responses containing private orders. Shared caches have special rules for Authorization, yet CDN or application cache configurations may differ, and token changes/revocations pose separate challenges.

For sensitive data, use **private/no-store** policies or shared caching mechanisms that are thoroughly threat-modeled and tested. Authorization and Vary do not replace origin permission checks.

### 8.2. Does a Query String Create a Different Cache Key?

In HTTP, the target URI includes the query string, so:

~~~text
GET /products?category=books&page=1
GET /products?category=books&page=2
~~~

are two distinct target URIs. However, some CDNs allow ignoring, normalizing, or allowlisting query parameters when generating cache keys. If **page** is configured to be ignored, the two pages can get mixed up.

Test in practice:

- Are URI, query filters, page, sort, and locale properly included in the cache key?
- Should non-influential tracking parameters be canonicalized or ignored?
- Are there sensitive filters/tenant identifiers that must never be trusted from the client to decide permissions?
- Is there a **cache poisoning** risk when a header or query parameter affects content yet is excluded from the key?

## 9. Requests with Authorization: How Should Caching Work?

**RFC 9111** has specific rules for **shared caches** handling responses to requests carrying **Authorization**: a shared cache must not normally reuse such a response unless an explicit standard-compliant response directive permits it (such as **public, s-maxage, must-revalidate**, subject to conditions). This is why **you cannot simply look at GET + 200 + max-age and conclude the CDN will store and share it**.

Example needing protection:

~~~http
GET /api/v1/me/orders HTTP/1.1
Authorization: Bearer <secret-token>
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"items":[{"id":"o-17","total":420000}]}
~~~

Contract rules:

1. **Public content:** can be shared via CDN if the resource is genuinely public and user-independent.
2. **Personalized content:** avoid storing in shared caches; private caches may store only if the contract allows.
3. **Sensitive content:** generally use no-store to prevent response storage in HTTP caches.
4. **Role/tenant changes:** invalidation/revalidation must account for current membership and permissions.
5. **Never turn credentials into public cache keys:** do not log Authorization headers, and never place secrets in URLs or metric labels.

**Key takeaway:** if a public GET still accepts an Authorization header while the response does not depend on the token, design the policy explicitly. Never add **public** just to "enable the CDN" for an endpoint with a personalized body.

## 10. Cache Invalidation After PUT, POST, PATCH, and DELETE

Caches do not automatically understand every database change. Under HTTP rules, when a cache receives a **non-error response** for an unsafe method, the cache is responsible for invalidating stored responses for the **target URI**, with additional rules for Location/Content-Location under applicable conditions.

For example:

~~~text
GET    /api/v1/products/p-101  -> 200, response cached
PUT    /api/v1/products/p-101  -> 200, modifies data
GET    /api/v1/products/p-101  -> must reflect new version per policy
~~~

A cache observing a successful PUT must invalidate data associated with the target URI per the rules. However, that **does not automatically resolve** caches for:

- lists like **GET /products?page=1**;
- search results like **GET /products?category=...**;
- aggregations like **GET /catalog/summary**;
- data stored in Redis, search indexes, or other application caches.

### 10.1. Dependency-Based Invalidation

For an e-commerce API:

~~~mermaid
flowchart LR
    W[PUT /products/p-101] --> DB[(DB)]
    DB --> EV[Update outbox/event]
    EV --> C1[Invalidate product detail]
    EV --> C2[Invalidate product lists]
    EV --> C3[Update search index]
    EV --> C4[Invalidate catalog summaries]
~~~

A reliable strategy needs to:

- identify which resources and representations depend on the modified record;
- guarantee update/invalidation events are not lost; consider transactional outbox in distributed systems;
- bound how long data may remain stale;
- provide retry mechanisms and lag observability;
- avoid treating PUT/DELETE responses as a GET cache entry;
- control ordering/generations so an older event does not overwrite a newer cache state.

**Never promise "PUT automatically clears every cache".** HTTP invalidation observes requests/responses and URIs; other distributed caches may not witness that transaction.

### 10.2. DELETE and Negative Caching

After a successful DELETE, a GET may return 404, and that 404 itself can be cached unless directives forbid it. If the resource is later restored/recreated at the same URI, the cache may continue serving the stale 404. Design TTLs for not-found responses or purge proactively upon resource recreation.

### 10.3. POST Creating a New Resource

After **POST /orders** creates an order and returns **201 Created**, you might see:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/o-17
Content-Type: application/json

{"id":"o-17","status":"CREATED"}
~~~

This POST response does not automatically populate **GET /orders/o-17** in every cache or update **GET /orders**. The client can use Location to GET the new resource; the system must invalidate affected lists if cached. Distinguish **Location** of the new resource from **Content-Location** describing the representation.

## 11. Easily Confused Status + Header Scenarios

### Scenario A: 200 Yet Not Stored

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"balance":1500000}
~~~

HTTP 200 does not override **no-store**. This is a successful response, yet HTTP caches must not store it.

### Scenario B: 404 Can Be Cached

~~~http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=30
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
~~~

A 404 response for a public resource may be cached for 30 seconds if other conditions hold. For resources that could be created shortly, a 30-second TTL means clients might keep seeing 404 during that window. Do not use public caching for 404s that leak user information.

### Scenario C: Long-Lived 301/308 Redirects

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/products/p-101
Cache-Control: public, max-age=86400
~~~

Permanent redirects can be cached. If you accidentally redirect to the wrong URI, clients/CDNs may keep using the old redirect. Plan URI migration and rollback before release.

### Scenario D: 304 Is Not an Empty JSON Resource

~~~http
HTTP/1.1 304 Not Modified
ETag: "v9"
Cache-Control: public, max-age=60
~~~

304 is used in **conditional requests**. It carries no new JSON body copy and should never be interpreted by an application as "the resource returned null".

### Scenario E: 206 Range and Partial Caching

~~~http
GET /videos/demo.mp4 HTTP/1.1
Range: bytes=0-999
~~~

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-999/10000
ETag: "video-v3"
Cache-Control: public, max-age=600
Content-Type: video/mp4

[1000 bytes of data]
~~~

Caches can handle byte ranges only according to HTTP rules and when supported. Do not treat 206 as a status for "partial batch API success".

### Scenario F: 429 and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Cache-Control: no-store
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
~~~

**Retry-After** is a hint on when to retry; it does not grant cache permission and does not replace rate-limiting policies.

## 12. Cache Decision Matrix for a REST API

| Endpoint/Response | Example Policy | Reason |
| --- | --- | --- |
| GET public product 200 | public, max-age=60, s-maxage=300, ETag | CDN offloads traffic, brief staleness tolerated |
| GET public category list 200 | public, max-age=30, Vary if variants exist | List changes, needs short TTL and invalidation |
| GET personal orders 200 | private, no-store | Avoid storing personal data in HTTP caches |
| GET personal settings 200 | private, no-cache, ETag | Private cache may store, but revalidate before use |
| GET unpublished resource 404 | no-store or very short policy-based TTL | Avoid negative cache errors once resource appears |
| POST create order 201 | no-store or dedicated policy | Do not use HTTP caching for idempotency |
| PUT update product 200/204 | Operation response not cacheable | Invalidate related representations |
| DELETE document 204 | Operation response not cacheable | Do not use this 204 as a GET body |
| GET public asset 200 | public, long max-age, immutable when hashed | Versioned assets rarely change |
| Gateway 503/504 | no-store; optional dedicated stale-if-error for public GET | Avoid caching and serving errors long-term |
| OPTIONS / preflight | Do not cache as ordinary GET response | Browser CORS preflight cache follows separate mechanism |

**Do not copy one policy to every endpoint.** Classify resources by visibility, change frequency, staleness tolerance, and leak impact.

## 13. Configuring Caching in Java/Spring Boot

Examples use **Spring Boot 3/Spring Web**, Java 17+. Code focuses on response headers; repositories, services, security, and DTO mapping must be built out per project.

### 13.1. Public Catalog GET with Cache-Control and ETag

~~~java
@RestController
@RequestMapping("/api/v1/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public ResponseEntity<ProductDto> getPublicProduct(@PathVariable UUID id) {
        ProductDto dto = service.findPublishedProduct(id);

        // Version must change whenever the public representation changes.
        String etag = "\"product-" + dto.id() + "-v" + dto.version() + "\"";

        return ResponseEntity.ok()
                .cacheControl(CacheControl.maxAge(Duration.ofSeconds(60))
                        .cachePublic())
                .eTag(etag)
                .body(dto);
    }
}
~~~

The snippet sets **max-age=60** and **public**. If you want **s-maxage=300**, configure the **Cache-Control** header explicitly instead of assuming `cachePublic()` generates s-maxage:

~~~java
return ResponseEntity.ok()
        .header(HttpHeaders.CACHE_CONTROL,
                "public, max-age=60, s-maxage=300")
        .eTag(etag)
        .body(dto);
~~~

**Notes:**

- Both snippets are samples in **the same example context**; do not put two returns in the same method.
- ETag must correspond to the **representation**. If version does not change when price, name, or body fields change, the validator is wrong and clients may get an incorrect 304.
- The example uses UUID; short IDs in HTTP examples are purely illustrative.
- **@GetMapping** does not automatically enforce authorization for private resources. Use public only if the endpoint truly returns public data.
- Spring MVC supports conditional requests; ETag/revalidation should rely on standard framework mechanisms or full condition evaluation rather than naive string equality on If-None-Match before returning 304.

### 13.2. Personal Data GET: Avoid HTTP Cache Storage

~~~java
@RestController
@RequestMapping("/api/v1/me")
public class MyOrdersController {

    private final OrderService service;

    public MyOrdersController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/orders")
    public ResponseEntity<List<OrderSummaryDto>> myOrders(
            Authentication authentication) {

        // Service must resolve the principal and check read permissions.
        List<OrderSummaryDto> orders = service.forPrincipal(authentication);

        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
                .body(orders);
    }
}
~~~

**Never** take userId from a query string to identify the data owner when the API has `/me` semantics. Any service/repository cache still requires its own tenant/user scoping, retention, and invalidation; HTTP headers do not configure Redis or JPA caches.

### 13.3. Controlled Conditional GET

A valid validation flow:

1. Authenticate and authorize (for private resources).
2. Resolve the representation and variant-accurate ETag.
3. Evaluate the **If-None-Match** precondition per HTTP semantics.
4. If matched and conditions hold, return 304 **with no response content** and required headers.
5. If unmatched, return 200 with body/ETag and the appropriate cache policy.

In Spring MVC, you can use **ServletWebRequest.checkNotModified(...)** or framework conditional response mechanisms. If implementing manually, properly handle weak comparison, multiple entity tags, `If-None-Match: *`, precedence over If-Modified-Since, and resource state. Never let 304 handling bypass authorization.

### 13.4. Update Operations and Invalidation

~~~java
@PutMapping("/{id}")
public ResponseEntity<Void> update(
        @PathVariable UUID id,
        @Valid @RequestBody UpdateProductRequest request) {

    service.updateProduct(id, request); // Checks permissions and version in service

    // PUT operation does not use this response to cache a GET representation.
    return ResponseEntity.noContent().build();
}
~~~

After commit, the system may need to invalidate the CDN for `/products/{id}`, related lists, and the search index. Returning 204 from a controller does not mean every independent cache has been purged. Design consistency lag according to business requirements and monitor invalidation failures.

## 14. CDN, Reverse Proxy, and Internal Caches: Avoid Confusing Scopes

A common REST architecture:

~~~mermaid
flowchart LR
    C[Browser / Mobile] --> P[CDN / Reverse proxy]
    P --> G[API Gateway]
    G --> A[Spring REST API]
    A --> R[(Redis/application cache)]
    A --> DB[(Database)]
~~~

Each component has its own mechanism:

| Layer | What to Configure/Verify |
| --- | --- |
| Browser HTTP cache | Response Cache-Control, ETag, Vary, private context |
| CDN / reverse proxy | Path/method/status policy, query handling, Authorization/cookies, cache key, TTL, purge |
| API gateway | May cache responses via plugins/filters; requires security and invalidation testing |
| Redis/application cache | Tenant/user/filter keys, TTL, permissions, locking, cache stampede |
| Database query cache/materialized view | Data correctness, refresh, access scope |

**Never assume a Cache-Control header emitted from Spring is honored by every layer.** Some CDNs have rules overriding TTL, stripping queries, bypassing origin Cache-Control, or caching errors under custom policies. Inspect actual configurations and test end-to-end.

### 14.1. Cache Stampede and Thundering Herd

When thousands of clients simultaneously perform ETag revalidation or miss the same URI after TTL expiration, the origin can be flooded. Consider:

- request coalescing/single-flight at the cache;
- jittered TTLs where appropriate;
- stale-while-revalidate for **public** data that tolerates delay;
- query throttling and timeouts at the origin;
- prewarming hot resources, paired with hit/miss metrics.

Do not apply stale-while-revalidate to sensitive data or information requiring strict consistency unless permitted by contract.

## 15. OpenAPI 3.1: Making Caching Explicit in the API Contract

Caching is typically expressed via **response headers** and descriptions in OpenAPI, rather than a vague boolean flag named `cacheable`.

~~~yaml
openapi: 3.1.0
info:
  title: Product API
  version: 1.0.0
paths:
  /api/v1/products/{id}:
    get:
      operationId: getProduct
      summary: View public product
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
        - name: If-None-Match
          in: header
          required: false
          schema:
            type: string
          description: Conditional GET using ETag of prior representation
      responses:
        '200':
          description: Current product representation
          headers:
            Cache-Control:
              schema:
                type: string
              description: 'Example: public, max-age=60, s-maxage=300'
            ETag:
              schema:
                type: string
              description: Validator for public representation
            Vary:
              schema:
                type: string
              description: Declare only when response varies by header
          content:
            application/json:
              schema:
                type: object
                required: [id, name, price]
                properties:
                  id:
                    type: string
                    format: uuid
                  name:
                    type: string
                  price:
                    type: number
        '304':
          description: Representation unchanged per conditional GET
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
        '404':
          description: Product not found
  /api/v1/me/orders:
    get:
      operationId: listMyOrders
      summary: Current principal's orders
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Caller's order list
          headers:
            Cache-Control:
              schema:
                type: string
              description: 'private, no-store'
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  properties:
                    id:
                      type: string
                    total:
                      type: number
        '401':
          description: Valid authentication missing
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

OpenAPI only **describes** expected headers/status codes. It does not enable caching, ensure the CDN honors TTLs, or handle invalidation. In production, include Problem Details error schemas and policy-aligned 404/401 examples.

## 16. Testing Caching by Method, Status, and Header

A test suite needs **an HTTP client, a realistic proxy/CDN configuration, and an origin with mutable state**. Testing Spring annotations in unit tests alone does not prove edge caching works properly.

### 16.1. Test Matrix

| ID | Scenario | Outcome to Verify |
| --- | --- | --- |
| C01 | GET public 200 max-age=60 | Response reusable while fresh, right cache key |
| C02 | GET public with ETag | TTL expires → conditional GET → 304 → valid body reused |
| C03 | GET public version change | Revalidation returns new 200, old body not used once conditions expire |
| C04 | GET private no-store | No shared/browser cache hits per policy |
| C05 | GET with Authorization | Shared cache does not store/reuse across permissions |
| C06 | Users A and B both call /me/orders | Never returns A's data to B |
| C07 | Vary: Accept-Language | vi/en headers receive matching variants |
| C08 | Vary: Accept-Encoding | Cache does not mix up gzip/br/identity |
| C09 | Query page=1 and page=2 | CDN cache key does not mix pages |
| C10 | Successful DELETE after cached GET | Target URI is properly invalidated |
| C11 | PUT updates product | Detail and list/search caches reflect invalidation policy |
| C12 | POST creates resource | Does not treat POST response as proof GET at same URL is updated |
| C13 | GET 404 then resource created | Negative caching does not persist past contract bounds |
| C14 | 301/308 redirect | Correct TTL and Location, URI change plan accounted for |
| C15 | 206 Range | Cache serves correct byte range and Content-Range |
| C16 | 304 | No response content; client/cache handles validator properly |
| C17 | 429 with Retry-After | Not cached by default like 200; client applies backoff |
| C18 | 503/504 | CDN does not store errors past policy; stale-if-error only when permitted |
| C19 | Token/role revoked | Cannot read unauthorized data via cache/304 |
| C20 | Client-modified headers | No cache poisoning via Origin/Vary/Host/query |
| C21 | HEAD on same URI as GET | Consistent metadata, no body returned; cache update rules correct |
| C22 | Concurrent cache miss | Does not cause stampede exceeding origin limits |
| C23 | Cache-Control no-cache | Cache may store but must revalidate before reuse |
| C24 | Cache-Control no-store | Response not stored per policy |
| C25 | max-age=60 with Age=40 | Remaining freshness reflects Age, not reset in full |

### 16.2. End-to-End 304 Testing

~~~bash
# 1. Fetch representation and ETag from test environment.
curl -i https://api.example.test/api/v1/products/11111111-1111-4111-8111-111111111111

# 2. Conditional request with received ETag.
curl -i \
  -H 'If-None-Match: "product-11111111-1111-4111-8111-111111111111-v9"' \
  https://api.example.test/api/v1/products/11111111-1111-4111-8111-111111111111

# 3. Modify test data, reuse old ETag:
# origin must return 200 with new representation/validator if changed.
~~~

The ETag in the second command is an **example** and must never be guessed in real tests; extract it from the prior response. The URL **api.example.test** is an illustrative hostname only.

When testing through caches, also inspect cache-emitted response headers (such as **Age**, **Via**, or vendor-specific headers). However, no universal debug header guarantees every CDN exposes hit/miss, so combine cache and origin metrics/logs.

### 16.3. Mandatory Security Tests

Create user A, user B, and private resources. Send A's GET, then B's GET to the same URI whose response depends on the principal. Verify:

- B receives neither A's body nor A's ETag without authorization;
- the response is not improperly reused by a shared cache;
- Vary/cache keys omit no required dimensions;
- 304 is not returned to a principal whose permissions were revoked;
- logs and metrics do not store tokens;
- cache invalidation takes effect when membership/policy changes.

A high cache hit ratio **is worthless** if the cache serves data to the wrong user.

## 17. Exercise: Cache Policy for an E-Commerce API

**Context:** a platform has the following APIs:

1. **GET /products/{id}** – public product; prices update a few times per day.
2. **GET /products?category=...&page=...** – public list, changes when products are added/deleted.
3. **GET /me/orders** – logged-in user's orders.
4. **GET /me/preferences** – private UI preferences; changes infrequently.
5. **POST /orders** – creates an order.
6. **PUT /products/{id}** – updates product information, admin-only.
7. **DELETE /products/{id}** – removes product from catalog.
8. **GET /products/{id}** may return 404 before a product is published.

The business wants to reduce DB queries without leaking orders and wants newly published products to appear quickly in lists.

### Task A – Policy Matrix

For each endpoint, record: method, typical status, cacheability, Cache-Control, ETag/Vary if needed, acceptable TTL, and rationale. Explain clearly why **POST/PUT/DELETE** cannot be cached like ordinary GETs.

### Task B – Invalidation

Draw the diagram when an admin edits a product:

~~~text
PUT product -> DB commit -> event/outbox -> invalidation
                                  -> detail cache
                                  -> category list cache
                                  -> search index
~~~

Explain how to handle failed events, update ordering, and cases where the CDN does not see the PUT request because an internal service performed the change.

### Task C – Security

Design policies for `/me/orders` and `/me/preferences`. Explain the differences among **private**, **no-cache**, and **no-store**, and describe how to prevent user A from receiving B's data via a shared cache.

### Task D – Testing

Design at least eight test cases, necessarily covering ETag/304, Age, Vary, Authorization, 404 negative caching, invalidation after PUT, and personal data.

### 17.1. Reference Solution Guide

| Resource | Suggested Policy | Notes |
| --- | --- | --- |
| GET product 200 | public, max-age=60, s-maxage=300, ETag | Public cache with bounded TTL |
| GET product list 200 | public, max-age=30; key includes filter/page/sort | Needs invalidation when catalog changes |
| GET /me/orders 200 | private, no-store | Avoid storing personal content |
| GET /me/preferences 200 | private, no-cache, ETag | Private cache stores but validates before reuse |
| POST /orders 201 | no-store | Order creation idempotency is a separate problem |
| PUT product 204 | PUT response not cacheable | Invalidate detail/lists |
| DELETE product 204 | DELETE response not cacheable | Invalidate detail/lists/search |
| GET product 404 | no-store or intentional short TTL | Avoid retaining errors right after product publication |

This is **one sample approach**, not universal TTL numbers for every system. When using a CDN, verify **s-maxage**, query-based keys, cookie/auth impact, cached error policies, and purge mechanisms.

A satisfactory answer identifies **acceptable staleness risk**, how personal data is protected, and how to test end-to-end, rather than merely listing headers.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming GET is always cacheable | Leaks private content | Evaluate auth, headers, status, and permissions |
| Assuming only 200 is cacheable | Overlooks 404/301/308 and negative caching | Check heuristic statuses and policies |
| Assuming 204 from DELETE is cacheable because 204 is heuristic | Confuses status with method | Evaluate method + status together |
| Using no-cache to forbid storage | Cache can still store | Use no-store when storage must truly be forbidden |
| Using private to forbid all caches | Browser/private caches can still store | Use no-store if needed |
| Using max-age=0 instead of no-store | Response still stored, can revalidate | Pick the directive matching the goal |
| Caching order-creation POST without considering semantics | Causes wrong behavior, fails to prevent duplicates | Use a proper idempotency contract |
| Returning 304 before auth | Reuses data after permissions are revoked | Check permissions before validation |
| Using an ETag that stays unchanged when JSON changes | Clients receive stale data | Tie validator to the representation |
| Forgetting Vary with multiple variants | Mixes languages/encodings | Vary on dimensions that alter the body |
| Setting only Vary: Authorization to protect private data | Shared caches can still be misconfigured | Use private/no-store and threat model |
| CDN ignoring queries in cache key | Mixes pages/filters | Verify query cache key configuration |
| Invalidating detail only, forgetting lists/search | Lists stay stale | Dependency invalidation and outbox |
| Caching 404 too long | Newly created resources still appear "not found" | Short TTL/no-store or purge |
| Using 206 for partial batch success | Misuses Range semantics | 206 is only for partial representations |
| Treating 429 and Retry-After as cache TTL | Clients/caches behave incorrectly | Separate retry policy from cache policy |
| Judging cache only by hit ratio | Fast yet unauthorized responses | Test security and freshness |

## 19. Summary Checklist

- [ ] I distinguish **storable**, **fresh**, **stale**, **revalidation**, and **invalidation**.
- [ ] I evaluate **method, status, headers, auth, and cache key** together.
- [ ] I know GET/HEAD are generally cacheable, while PUT/DELETE responses are not cacheable.
- [ ] I do not treat POST responses as cacheable by default.
- [ ] I can name heuristic statuses like 200, 301, 308, 404, and 410.
- [ ] I know 304 is used for revalidation and has no response content.
- [ ] I distinguish **no-cache**, **no-store**, **private**, **public**, **max-age**, and **s-maxage**.
- [ ] I understand Age/Date and do not reset TTL simply because a response hits a new cache.
- [ ] I know how to use ETag/If-None-Match and Last-Modified with proper semantics.
- [ ] I use Vary per variant and prevent cache keys from mixing users, tenants, or queries.
- [ ] I check permissions before returning 304 for private resources.
- [ ] I handle Authorization properly and prevent CDNs from mis-caching personal data.
- [ ] I have an invalidation strategy for detail, lists, and search after writes/deletes.
- [ ] I control 404 negative caching and redirect caching.
- [ ] I have OpenAPI docs, HTTP/CDN tests, and observability for hit/miss, age, stale, and revalidation.
- [ ] I recognize the boundary between HTTP caching and in-application caches.

**Takeaway:** **Cacheability is never determined by a single signal.** GET + 200 is not enough, 404 is not automatically "uncacheable", and no-cache does not mean no-store. Sound REST API design coordinates **method semantics, status codes, headers, permission scopes, freshness, revalidation, and invalidation** to balance performance with correctness and security.

### Standard References

- **RFC 9110 – HTTP Semantics:** method properties, cacheability by method/status, Content-Location, ETag, and conditional requests.
- **RFC 9111 – HTTP Caching:** cache storage, cache keys, freshness, validation, invalidation, Authorization, and Cache-Control directives.
- **RFC 5789 – PATCH Method for HTTP:** PATCH semantics and specific caching conditions.
- **RFC 5861 – HTTP Cache-Control Extensions:** stale-while-revalidate and stale-if-error.
- **RFC 8246 – HTTP Immutable Responses:** the immutable directive.
- **OpenAPI Specification 3.1:** describing HTTP headers, responses, and security.
- **Spring Framework / Spring Boot:** ResponseEntity, CacheControl, conditional request support with ETag.
