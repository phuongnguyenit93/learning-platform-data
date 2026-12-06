# Temporary and Permanent Redirects

Suppose an online store changes a product page's address:

~~~text
Old URL: https://shop.example.com/products/42
New URL: https://shop.example.com/catalog/42
~~~

If the store wants clients to use the new address **long-term**, the server can return:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /catalog/42
Content-Length: 0
~~~

Conversely, if the system is only **temporarily** forwarding requests to an endpoint during maintenance, it can return:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /maintenance/products/42
Cache-Control: no-store
Content-Length: 0
~~~

Both responses have a **Location** field and both can cause the client to send a follow-up request, yet they **do not make the same promise about the resource's address**. Furthermore, if the initial request is POST, the difference between **301/302** and **307/308** also affects the **HTTP method and request body**.

The lesson **"Temporary and Permanent Redirects"** belongs to the **Redirects** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. This topic sits within the HTTP request-response journey through URLs, methods, status codes, headers, bodies, connections, and protocol versions; it is especially important when designing APIs, operating redirects, caching, content negotiation, and troubleshooting client-server issues.

**Learning outcomes:**

- Distinguish the meanings of **permanent** and **temporary redirects** at the HTTP layer, avoiding treating them as absolute guarantees of lifetime.
- Choose correctly among **301 Moved Permanently**, **308 Permanent Redirect**, **302 Found**, **307 Temporary Redirect**, and recognize the distinct role of **303 See Other**.
- Understand why **POST can turn into GET** with certain codes, whereas **307/308 preserve the method** when the client follows the redirect.
- Analyze **Location**, relative/absolute URIs, queries/fragments, redirect chains, and loops.
- Predict the impact on **HTTP caches, browsers, crawlers, bookmarks, SEO, API clients, CDNs, and reverse proxies**.
- Experiment with redirect choices using **curl, Java HttpClient, Spring MVC, and illustrative proxy configurations**.
- Assess risks involving **credentials, cross-origin, HTTPS downgrades, redirect loops, open redirects, and SSRF**.

## 1. What Is a Redirect in an HTTP Cycle?

An HTTP redirect takes place over two independent steps:

~~~text
Client                                  Server
  |                                      |
  | GET /old HTTP/1.1                    |
  |------------------------------------->|
  |                                      |
  | HTTP/1.1 301 Moved Permanently       |
  | Location: /new                       |
  |<-------------------------------------|
  |                                      |
  | Decide whether to follow redirect?   |
  |                                      |
  | GET /new HTTP/1.1                    |
  |------------------------------------->|
  |                                      |
  | HTTP/1.1 200 OK + response body      |
  |<-------------------------------------|
~~~

A redirect **does not automatically execute the next request on the server side**. The server returns a 3xx response; the client evaluates the status, Location, method, security policy, and forwarding capability before issuing another request.

| Component | Example | Purpose |
|---|---|---|
| **Status** | **301**, **302**, **307**, **308** | Determines the type of redirect |
| **Location** | **/new** | URI reference indicating the redirect target |
| **Cache-Control** | **max-age=3600**, **no-store** | Controls storage/reuse of the response within HTTP cache limits |
| **Method** of old request | **GET**, **POST**, **PUT** | May be preserved or changed depending on the status |
| **Request body** | JSON/file upload | Must check whether it must be resent and is replayable |
| **3xx response body** | HTML describing the new link | May be present, but does not determine the target URL |

A client can return the raw **301/302/307/308** status to the application if auto-follow mode is disabled. Therefore, when "the API returns 307", it is not necessarily a server error; the client may be designed to control redirection itself.

## 2. What Do "Temporary" and "Permanent" Actually Mean?

At the HTTP layer, the difference lies in **how the server describes the relationship between the old target URI and the new URI**:

- **Permanent redirect:** the server announces that the target resource has been assigned a more permanent URI, and clients may consider updating old links.
- **Temporary redirect:** the server reports that the resource is temporarily at a different URI; clients should continue using the old URI for future requests unless instructed or governed by another policy.

### 2.1. Permanent does not mean "cannot be changed back"

~~~text
/v1/guide --308--> /docs/guide
~~~

The address **/docs/guide** may be organized as the long-term preferred URI, yet administrators can still change routing in the future. HTTP **308** does not lock the server forever.

However, some clients, browsers, crawlers, and caches may **remember** a permanent redirect. Consequently, rolling back or fixing a mistaken permanent redirect is usually harder than with a temporary redirect.

### 2.2. Temporary does not mean "only for a few seconds"

~~~text
/checkout --307--> /checkout-blue
~~~

The server may keep the redirect for many days during a rollout phase. The meaning remains that clients should not treat **/checkout-blue** as the permanent replacement URI for **/checkout**.

**The actual duration** and **how clients/caches are allowed to remember the response** also depend on cache headers and operational behavior, not just the word *temporary* in the status name.

### 2.3. An example of choosing right

| Situation | Nature | Redirect type to consider |
|---|---|---|
| Changing official documentation path from **/help** to **/docs** | Permanent | **301** or **308** |
| Changing API hostname from **old-api.example.com** to **api.example.com** while requiring method preservation | Permanent, keep method | **308** |
| Temporarily redirecting GET to a status page during maintenance | Temporary | **302** or **307** depending on method policy |
| Temporarily forwarding a PUT to another upstream, needing to keep PUT | Temporary, keep method | **307** |
| After a successful POST, client needs to GET the receipt page | "See another result", not purely permanent/temporary | **303 See Other** |
| Client sends conditional GET, representation unchanged | Not a redirect | **304 Not Modified** |

**There is no single best status for every case**. You must weigh permanence, HTTP method, operation state, body replay capability, and the target client ecosystem.

## 3. The Four Core Codes: 301, 308, 302, 307

| Code | Name | URI Persistence | Preserves method when followed? |
|---|---|---|---|
| **301** | Moved Permanently | Permanent | For POST, user agent may switch to GET for historical compatibility |
| **308** | Permanent Redirect | Permanent | Yes |
| **302** | Found | Temporary | For POST, user agent may switch to GET for historical compatibility |
| **307** | Temporary Redirect | Temporary | Yes |

Under current HTTP Semantics specifications:

- **301/302:** user agents are permitted to replace **POST with GET** for the next request in defined situations, for compatibility with historical client behavior.
- **307/308:** designed to **keep the request method unchanged** when automatically redirecting.
- For non-POST methods, do not infer an arbitrary right to change the method; follow the exact status/client specification in use.

### 3.1. 301 Moved Permanently

~~~http
GET /old-pricing HTTP/1.1
Host: shop.example.com
~~~

Response:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /pricing
Content-Length: 0
~~~

When the client follows the redirect, a new GET to **/pricing** is usually appropriate. Clients can treat the new URI as the permanent link. **301 is often well-suited for canonical GET URLs**, but with POST you must understand the risk of method conversion.

### 3.2. 308 Permanent Redirect

~~~http
PUT /api/v1/orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"status":"paid"}
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders/42
Content-Length: 0
~~~

If the client follows the redirect, it must **preserve PUT** per 308 semantics, without converting it to GET. **308** is the choice to consider when an API endpoint changes its URI permanently and **must not alter the method**.

**Warning:** 308 does not guarantee the operation is safe to replay. You must account for body streams, the pre-redirect request's outcome, idempotency, and client policies.

### 3.3. 302 Found

~~~http
GET /today-special HTTP/1.1
Host: shop.example.com
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: /campaigns/weekend
Cache-Control: no-store
Content-Length: 0
~~~

The server can temporarily direct shoppers to the campaign page while keeping **/today-special** as the link clients should use in the future. **302** does not force the server to restore the old URI after a few minutes; it simply indicates a temporary redirection state.

### 3.4. 307 Temporary Redirect

~~~http
POST /api/uploads HTTP/1.1
Host: uploads.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /api/uploads-node-b
Content-Length: 0
~~~

A client following the redirect must use **POST** to the new target. If the body can only be read once or cannot be safely replayed, the client may stop, refuse, or report an error per policy. **307 does not turn a one-shot stream into a replayable stream**.

### 3.5. Two independent decision axes

~~~text
                          Preserve method
                     Not guaranteed    Guaranteed
                 +----------------+----------------+
    Permanent    |  301           |  308           |
                 +----------------+----------------+
    Temporary    |  302           |  307           |
                 +----------------+----------------+
~~~

If you want a rule of thumb:

**URL persistence picks the row (permanent/temporary). Method preservation requirement picks the column (301/302 vs 308/307).**

The diagram only covers the four basic codes and does not replace the distinct roles of **303 See Other**, **300 Multiple Choices**, and **304 Not Modified**.

## 4. 303 See Other and 3xx Codes Outside the Pairs Above

### 4.1. When viewing the result of a POST: 303

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
~~~

The server processes it successfully and returns:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Content-Length: 0
~~~

The client can issue a new retrieval request:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

**303** does not merely say "the old address moved temporarily"; it points to another resource to **view the result** of the request. The **POST → 303 → GET** (*Post/Redirect/Get*) pattern separates the write operation from the result-display operation. It does not by itself prevent all duplicate creations if the client can resend the original POST.

### 4.2. 304 Not Modified is not a redirect

~~~http
GET /docs/guide HTTP/1.1
Host: docs.example.com
If-None-Match: "guide-v5"
~~~

Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v5"
Cache-Control: max-age=60
~~~

**304** allows the cache to use a stored representation when conditions are met, **not pointing to a new target URL**. Do not write code like "for every 3xx, read Location to send a new request".

### 4.3. 201 Created + Location is also not a redirect

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123}
~~~

**201 Created** indicates a resource was created; Location identifies the URI of the primary newly created resource. The client is **not required to automatically GET** Location because this is not a 3xx redirect.

### 4.4. Content-Location is not the same as Location

**Content-Location** provides metadata about a URI associated with the response's representation under HTTP semantics. It is not a navigation directive. Do not use Content-Location in place of Location in a redirect engine.

### 4.5. 300 Multiple Choices

**300** can appear when a resource has multiple representation/target choices, and the server may supply Location for a preferred choice. It does not pair separately with 301/302, and clients should not automatically lump all 3xx statuses into the same policy.

## 5. Method and Body: Why Status Selection Matters Greatly for APIs

For GET, the difference between 301 and 308 or between 302 and 307 often goes unnoticed because the client continues with GET if it follows the redirect. For **POST, PUT, PATCH, and DELETE**, a wrong choice can cause the client to send the wrong kind of request.

### 5.1. Next-request prediction table

| Original request | Redirect response | Behavior to consider when client follows |
|---|---|---|
| **GET /old** | **301 Location: /new** | GET /new |
| **GET /old** | **308 Location: /new** | GET /new |
| **POST /old** | **301 Location: /new** | Some clients are allowed to switch to GET |
| **POST /old** | **308 Location: /new** | Keeps POST |
| **POST /old** | **302 Location: /new** | Some clients are allowed to switch to GET |
| **POST /old** | **307 Location: /new** | Keeps POST |
| **POST /checkout** | **303 Location: /receipt** | Typically GET /receipt |
| **PUT /old** | **307 Location: /new** | Keeps PUT |
| **PUT /old** | **308 Location: /new** | Keeps PUT |

This table reflects the **semantics needed for choosing a status**, not a promise that every HTTP client automatically follows every redirect. Body replayability, authentication policies, target schemes, and hop limits can block the process.

### 5.2. Preserving the method does not guarantee every byte can be replayed

A client sends a large file from a one-shot stream:

~~~text
POST /uploads
body = one-shot InputStream
~~~

The server returns **307** to another node. The HTTP status requires not changing the method when following, yet the client might:

- lack the body because the stream was already consumed;
- refuse to replay automatically due to risk of differing data/length;
- need a new body publisher capable of regenerating the content;
- decline to redirect automatically due to the library's safety policy.

Therefore, if an upload API uses 307/308, you must **design the upload protocol** and client contract appropriately, not merely change a status number in the response.

### 5.3. Requests with side effects and idempotency

A POST creating an order or charging payment **may be non-idempotent**. If a request was partially processed by the backend and then the client resends it due to a connection/redirect issue, there is a risk of duplicate creation.

To handle this:

1. Avoid replaying requests with side effects if the outcome of the prior request is unclear.
2. If the API supports **Idempotency-Key**, use a consistent key and ensure the server enforces the contract properly.
3. For PUT, which is normally designed as idempotent, you still need to understand system state and responses.
4. Avoid using redirects as an internal orchestration mechanism when it forces Internet clients to resend large payloads unnecessarily.

**307/308 preserve the method; they do not guarantee idempotency, atomicity, or safety on retry.**

### 5.4. Do 301/302 always convert POST to GET?

**No.** The semantics permit user agents to convert POST to GET in historical compatibility cases, but whether it converts depends on the client. If you need a **guarantee of preserving the method**, choose **307/308** instead of relying on an implicit client setting.

### 5.5. Why not use 303 to preserve POST?

**303** is designed for the client to view another resource, typically via GET after an operation. If the goal is to forward the same write request to another URI, **303 is not an appropriate choice**.

## 6. Location: Target URL Must Be Resolved Properly Before Following

The status only states the **type of redirect**; the **Location** field states **which address**. Location can be a **URI reference**, not necessarily an absolute URL.

Suppose the request is:

~~~text
https://api.example.com/v1/items/42?view=detail
~~~

| Location | URI after resolution |
|---|---|
| **/v2/items/42** | https://api.example.com/v2/items/42 |
| **43** | https://api.example.com/v1/items/43 |
| **../43** | https://api.example.com/v1/43 |
| **?view=summary** | https://api.example.com/v1/items/42?view=summary |
| **//cdn.example.net/items/42** | https://cdn.example.net/items/42 |
| **https://other.example.net/a** | https://other.example.net/a |
| **#details** | https://api.example.com/v1/items/42?view=detail#details |

The client resolves against the **target URI of the request that produced the response**. Do not resolve against the upstream hostname used by a reverse proxy or against the first request's URL if multiple redirect hops have occurred.

### 6.1. Trailing slash affects relative Location

~~~text
Base:     https://example.com/docs
Location: next
Resolved: https://example.com/next

Base:     https://example.com/docs/
Location: next
Resolved: https://example.com/docs/next
~~~

Adding or removing a trailing slash on the base can route the request to a different endpoint.

### 6.2. Query-only reference replaces old query

~~~text
Base:     https://example.com/books?tag=java&page=1
Location: ?page=2
Resolved: https://example.com/books?page=2
~~~

**tag=java** is not preserved automatically in the target URI. If filters must be retained, the server must emit a Location containing all desired parameters.

### 6.3. Fragment inheritance in 3xx redirects

The user opens **https://docs.example.com/old#install**; the HTTP request does not carry **#install**:

~~~http
GET /old HTTP/1.1
Host: docs.example.com
~~~

The server returns:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
~~~

Because Location **specifies no fragment**, the user agent handles the redirect as if the original fragment were inherited: **https://docs.example.com/new#install**.

If Location is **/new#overview**, the new fragment replaces **#install**. If Location is **/new#**, the explicit empty fragment **does not** inherit the old fragment.

Fragment inheritance applies to 3xx redirects under HTTP Semantics, not because the server saw the fragment. A fragment can even be inherited when switching **across origins**, which must be considered if the fragment carries sensitive data.

### 6.4. Relative Location can change the hostname

~~~http
HTTP/1.1 302 Found
Location: //auth.example.net/login
~~~

Two leading slashes mark a **network-path reference**: with an HTTPS base, the target URI is **https://auth.example.net/login**, not path **//auth.example.net/login** on the old host.

**Do not use a check like "if Location lacks https:// then it's always same-origin".** You must parse and resolve, then inspect the actual scheme, host, and port.

### 6.5. Percent-encoding in path/query

~~~text
Location: /files/a%2Fb
Location: /files/a/b
~~~

These strings can be interpreted differently by routers because **%2F** is a percent-encoded slash, whereas a raw slash separates path segments. Do not decode the entire Location before classifying URI structure or checking permissions.

## 7. "Permanent" Does Not Mean "Cache Forever": Understanding HTTP Caching

An important difference between permanent and temporary redirects is **response cacheability**.

### 7.1. 301 and 308 are cacheable under HTTP rules

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /docs/new
Cache-Control: public, max-age=86400
Content-Length: 0
~~~

Caches are allowed to use the response under **HTTP caching conditions** during the freshness lifetime if satisfied. In this example, **max-age=86400** is 86,400 seconds, or 24 hours. After that interval, a cache may have to revalidate or fetch a fresh response per applicable rules; **permanent does not imply infinite cache duration**.

Status codes **301** and **308** belong to those for which caches may apply heuristic freshness under RFC 9111 rules in appropriate conditions. Therefore, even if the server omits an explicit Cache-Control header, do not assume clients will immediately re-query on every visit.

### 7.2. 302 and 307 are cacheable if metadata allows

~~~http
HTTP/1.1 302 Found
Location: /campaign
Cache-Control: public, max-age=60
Content-Length: 0
~~~

This is a **temporary** redirect, yet the response has explicit freshness information. It can be cached when other conditions are satisfied.

Conversely:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /temporary-node
Cache-Control: no-store
Content-Length: 0
~~~

**no-store** instructs caches not to store the response per HTTP rules. For a redirect route depending on rapidly changing operational state or sensitive data, this policy may be more suitable than long-term storage.

**Do not assume 302/307 is always no-cache, or 301/308 always has infinite max-age.**

### 7.3. The 3xx response and final response have separate cache keys

~~~text
GET /old
   |
   | Response: 301 Location: /new
   | Cache entry A if permitted
   v
GET /new
   |
   | Response: 200 + JSON/HTML
   | Cache entry B if permitted
   v
Content
~~~

**Caching a redirect** is not caching the final 200 response. A cache can remember a 301 yet still need to hit the new URI to fetch the representation.

### 7.4. Cache keys must not drop queries arbitrarily

~~~text
/docs?lang=vi
/docs?lang=en
~~~

The server may redirect each URL to a different language directory. If a CDN uses only the path **/docs** as the cache key, the Vietnamese 3xx response could be served for English. HTTP caches and any cache-key configurations must distinguish target URIs and variants per contract.

### 7.5. Vary when redirect depends on request headers

~~~http
GET /docs HTTP/1.1
Host: docs.example.com
Accept-Language: vi
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=60
~~~

If Location is selected based on **Accept-Language**, consider **Vary** and an appropriate cache policy. Cache semantics do not vanish merely because the response is 3xx.

### 7.6. A wrong permanent redirect can cause long-lasting outages

For example, the server accidentally publishes:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://wrong.example.net/
~~~

Even after fixing the server, some clients/caches may still use the old response. A recovery plan must account for browser/CDN/proxy caches, freshness, invalidation, and whether clients remembered the new link.

**Deployment advice:** Before releasing a permanent redirect on high-traffic URLs, thoroughly verify the target, method semantics, TLS, final response, caching, and rollback options.

## 8. Long-Term URL Transitions: Migration Planning

Suppose an API changes its domain name:

~~~text
Before: https://old-api.example.com/v1/orders/42
After:  https://api.example.com/v2/orders/42
~~~

A migration plan is not just adding a 301 response.

### 8.1. Classify endpoints before choosing codes

| Old endpoint | Common method | Purpose | Choice to consider |
|---|---|---|---|
| **GET /docs/old** | GET/HEAD | Read documentation | Permanent 301 or 308 |
| **GET /products/42** | GET/HEAD | Read product | 301 or 308 |
| **POST /orders** | POST | Create order | 308 if POST must be preserved across URI move |
| **PUT /orders/42** | PUT | Update resource | 308 if moving endpoint permanently while keeping PUT |
| **POST /checkout** | POST | Perform operation then view receipt | 303 if target is result representation |
| **GET /promotion** | GET | Redirect campaign for a period | 302/307 if not wanting to replace URI permanently |

If the new URI has a different contract (different request body schema, auth, or method), **a redirect does not automatically translate the API contract**. In that case you need versioning, an adapter, or clear migration instructions rather than letting clients forward raw requests to an incompatible endpoint.

### 8.2. Preserve query parameters semantically

Server receives:

~~~text
https://old-api.example.com/v1/orders?status=paid&page=2
~~~

The migration response should consider targeting:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/v2/orders?status=paid&page=2
~~~

Do not drop **status=paid** and **page=2** if the new URI still supports those filters. Conversely, do not unconditionally retain all old parameters if they contain secrets or are incompatible with the new API.

### 8.3. Maintain old URIs and test clients

Before announcing:

1. Define the **new canonical URI** and how long the old URL will remain supported.
2. Check every method used: GET, HEAD, POST, PUT, DELETE, PATCH.
3. Verify scheme, hostname, certificate, port, and DNS resolution of the new URL.
4. Determine whether path/query, access permissions, token audience, or cookie scope change.
5. Check whether existing clients automatically follow 308/307 or only understand 301/302; do not assume every library follows automatically.
6. Verify whether request bodies are replayable and whether the backend protects non-idempotent operations.
7. Set cache policy, monitor logs, and cap redirect chains.
8. Announce openly to API consumers if the contract changes.

### 8.4. Do not build long chains of permanent redirects

~~~text
/v1/orders -> /legacy/orders -> /v2/orders -> /orders
~~~

Clients must send more requests to reach the final target; each hop adds latency, connection errors, auth checks, and cache interactions. Whenever possible, redirect old URLs **directly to the current canonical URI**.

Shortening a chain should only be done when it does not alter method semantics, body, query, or access permissions. A chain with mixed statuses cannot unconditionally be replaced by a single 301 just to "be faster".

### 8.5. Rollback must be designed upfront

If a rollout goes wrong:

- You can disable the redirect on the server, yet caches/clients may still remember 301/308.
- You may need to keep the new URI working for clients that already switched over.
- You may need to adjust cache/CDN policies and handle both old and new links during recovery.
- You cannot guarantee that "reverting the config automatically returns every client to the old URL".

**A permanent redirect is a significant client compatibility change**, not just a rewrite rule in a proxy.

## 9. Temporary Redirects: Maintenance, Experiments, and Rollouts

Temporary redirects are usually appropriate when **the old public URI remains the address clients should continue using**.

### 9.1. Maintenance on a read endpoint

~~~text
GET /catalog/42
  |
  | 302 Location: /maintenance/catalog/42
  v
GET /maintenance/catalog/42
~~~

If the server wants to display a temporary page during maintenance, **302** can express the intent cleanly. However, if the maintenance target is merely a notice page rather than containing the requested resource data, **503 Service Unavailable** with **Retry-After** sometimes communicates service status more accurately than a redirect.

**Not every maintenance window requires returning 302.** Decide based on whether the client needs to **view another resource** or know that **the service is temporarily unavailable**.

### 9.2. Temporarily shifting POST/PUT to another processing region

Suppose a gateway wants clients to send a request with a body to another URI while shifting servers:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://uploads.example.com/region-b/files
Cache-Control: no-store
Content-Length: 0
~~~

**307** is more suitable than 302 when POST/PUT must be preserved. However, Location changes origin, so the client must evaluate:

- Is the target endpoint authorized to receive the body/credentials?
- Does the HTTP client allow following cross-origin redirects?
- Is the body replayable?
- Does the target URL have a valid TLS hostname/certificate?
- Does the write operation have duplicate prevention?

If those answers are unclear, **do not simply use 307 to move large uploads across the Internet**.

### 9.3. A/B testing and traffic distribution

A website might distribute a portion of users from **/home** to **/home-b** during an experiment:

~~~http
HTTP/1.1 302 Found
Location: /home-b
Cache-Control: private, no-store
~~~

**302** signifies that the original URL remains the URI to visit in the future; configuration can return **/home-a** or **/home-b** on other occasions.

When redirects depend on user/cookie/experiment assignment, watch out for:

- Sticky assignment rules so users do not bounce continuously between variants.
- Ensuring caches/proxies do not leak personalized responses to others.
- Proper handling of HTTP headers such as Cookie/Authorization and Cache-Control.
- Avoiding redirect chains or loops between the two variants.
- Not assuming crawlers/browsers will treat the experimental URL as the canonical address.

### 9.4. Do not use a temporary redirect to replace a permanent migration indefinitely without intent

A system may keep a 302 for months while unsure whether the new URL will be canonical. This is semantically valid as long as the old address is still recognized as primary. However, once the decision to change URIs is settled, using a permanent redirect alongside a cache/client migration plan may be more appropriate.

**Temporariness is a property of the current URI relationship**, not a timer built into the status code.

## 10. Browsers, Crawlers, and SEO: Understanding the Scope of Claims

A redirect is an HTTP signal, while browsers, crawlers, and search engines have **their own handling policies**. Do not turn status-code knowledge into absolute promises about rankings or indexing.

### 10.1. When users visit via browser

A browser typically follows valid HTTP(S) redirects during page navigation, but may stop due to:

- Too many redirects.
- Unsupported target scheme/URL.
- TLS, DNS, or connection issues to the new target.
- Mixed-content, HSTS, cookie, and cross-origin resource policies.
- User authentication, access permissions, or method/body handling.

Browsers may **remember** permanent redirects, update history, or use caches depending on version and policy. There is no guarantee every browser exhibits identical behavior for all 301/308 responses.

### 10.2. When crawlers follow links

Many search engines treat permanent redirects as a **signal** that the target URI should be preferred long-term; temporary redirects usually indicate the source URI is still maintained.

However:

- There is no guarantee a crawler will index the target URL immediately.
- There is no guarantee 301 and 308 yield identical SEO outcomes across all search engines or eras.
- There is no guarantee 302/307 cannot result in selecting the target URL in some practical scenarios.
- Redirect chains, target content, 404/5xx errors, robots policies, and crawlability all affect outcomes.

Therefore, for SEO questions, check the **official and latest documentation of each search engine** when deploying, rather than treating HTTP statuses as ranking algorithms.

### 10.3. Using canonical URLs in HTML

~~~html
<link rel="canonical" href="https://docs.example.com/new-guide">
~~~

A **rel=canonical** link is metadata stating the preferred URL for systems that consume that metadata. It is **not an HTTP redirect** and does not force browsers to make a new request. By contrast, 301/308 is an **HTTP response** with Location; browsers can actually redirect.

### 10.4. When changing documentation paths

Example:

~~~text
https://docs.example.com/guides/old
  -> 301 Location: /guides/current
~~~

Beyond the status, you should:

1. Ensure the target URI returns equivalent content or a genuine semantic replacement.
2. Avoid redirecting to an unrelated generic homepage.
3. Verify internal links, sitemaps, and API docs are updated to the new URI.
4. Keep the old route available long enough per the migration and cache plan.
5. Monitor 404s, 5xx errors, redirect chains, and client feedback.

## 11. Redirects Across Origins: Connections, TLS, and HTTP Versions

The client is calling:

~~~text
https://api.example.com/v1/orders/42
~~~

The server returns:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://orders.example.net/v2/orders/42
~~~

If the client follows the redirect, it may need to:

1. Parse the target URI for scheme, host, port, and path/query.
2. Resolve hostname **orders.example.net** via DNS.
3. Establish or reuse a permitted connection to the appropriate host/port.
4. Validate TLS/certificate of the target origin.
5. Build the new request with the **method** dictated by the redirect status.
6. Select cookies/credentials/headers per origin and client policy.
7. Receive the new response, which might itself be 3xx or another status.

### 11.1. Same-origin and cross-origin

The origin of an HTTP(S) URL is based on **(scheme, hostname, effective port)**.

| Old URI | New URI | Same origin? |
|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Yes |
| https://api.example.com/a | https://api.example.com:443/b | Yes (effective port 443) |
| https://api.example.com/a | https://api.example.com:8443/b | No |
| https://api.example.com/a | http://api.example.com/b | No |
| https://api.example.com/a | https://orders.example.com/b | No |

Redirecting to another path does not necessarily change origin; redirecting to port 8443, the HTTP scheme, or a different hostname can change origin.

### 11.2. HTTPS to HTTP is a security issue, not just a URI change

~~~http
HTTP/1.1 302 Found
Location: http://api.example.com/new
~~~

This switches from the HTTPS scheme to HTTP; if the client follows, the new hop may lack TLS. Browsers or HTTP clients may restrict or reject downgrades according to policy.

Specifically, a **permanent redirect HTTP → HTTPS** does not mean every subsequent request is automatically upgraded across all clients. For web security, **HSTS** and starting with HTTPS URLs can be used; these are mechanisms distinct from status 301/308.

### 11.3. HTTP/1.1, HTTP/2, and HTTP/3 share the same status meanings

In HTTP/1.1, a request has a request line:

~~~http
GET /old HTTP/1.1
Host: api.example.com
~~~

In HTTP/2, target information is usually expressed via pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /old
~~~

HTTP/3 uses corresponding request semantics over QUIC. **Status codes 301/302/307/308 retain their HTTP redirect semantics**, regardless of whether the network stack switches between HTTP/1.1, HTTP/2, and HTTP/3 across hops.

**Do not assume a 308 response forces the client to keep the same connection or HTTP version**. The new target may be a different origin using a different transport protocol.

## 12. Reverse Proxies, Load Balancers, and Public URLs

A client accesses:

~~~text
https://api.example.com/v1/orders/42
~~~

The gateway forwards the request to:

~~~text
http://orders-service:8080/orders/42
~~~

The backend returns 301:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: http://orders-service:8080/orders/43
~~~

**This is usually a wrong Location for an Internet client.** Clients cannot necessarily resolve internal service names or reach port 8080.

### 12.1. Public URI differs from upstream URI

In this example, a Location matching the public contract could be:

~~~http
Location: https://api.example.com/v1/orders/43
~~~

Or a reference from the public origin root:

~~~http
Location: /v1/orders/43
~~~

If the backend returns **Location: /orders/43**, the client resolves to **https://api.example.com/orders/43**, possibly missing the public prefix **/v1/**. **A relative Location does not automatically know about gateway path rewrites**.

### 12.2. Forwarded headers need a trust boundary

A proxy can supply:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

However, the backend should only trust this metadata when set by a **trusted proxy** and after client-spoofed headers have been stripped or overwritten at the edge. Otherwise, the app can emit a Location pointing to an externally controlled host.

### 12.3. Permanent HTTPS redirect loop

A backend has a rule:

~~~text
If request scheme is http -> 308 Location: https://api.example.com/path
~~~

But the gateway receives HTTPS from the browser, terminates TLS, and forwards internal HTTP. The backend always sees HTTP and keeps issuing 308:

~~~text
Browser HTTPS -> Gateway -> Backend HTTP
                              |
                              v
                          308 to HTTPS
                              |
Browser HTTPS -> Gateway -> Backend HTTP
                              |
                              v
                             ...
~~~

This loop happens **not because HTTP 308 is wrong**, but because the system misidentifies the public scheme. You must designate which layer handles redirects, pass trustworthy scheme info, and test deployment end-to-end.

### 12.4. Path changes across proxy and controller

If public path **/v1/orders/42** is rewritten to upstream path **/orders/42**, the backend should not build Location from the internal request URI without accounting for the public prefix. This applies to both **temporary** and **permanent** redirects; only persistence and method semantics differ.

### 12.5. Permanent redirects at the proxy or in the application?

- **The proxy** can handle canonical hostname, scheme, or stable path rules across multiple services.
- **The application** usually understands business logic: which resource moved, the new URI of an order/product, and whether to return 303 after POST.
- **The client** decides whether to follow the redirect and how to issue the new request.

A small change in the proxy can affect all endpoints, including POST and PUT. Therefore, test **HTTP methods**, rather than only opening a GET in a browser and concluding the 301/308 rule is right.

## 13. Security When a Redirect Changes the Target URL

A syntactically valid redirect can still be dangerous if a client or server follows a URI outside permitted bounds.

### 13.1. Open redirect

An endpoint:

~~~text
https://shop.example.com/login?next=<destination>
~~~

may send the user to the URL in the **next** parameter after login. If the application uses the raw **next** value as Location without validation, it can be abused to redirect to an untrusted host.

Trap example:

~~~text
next=//untrusted.example.net/landing
~~~

After URI resolution in an HTTPS context, this is **https://untrusted.example.net/landing**, **not** a path inside shop.example.com.

**Mitigation:** Define a target URI policy, parse/resolve the URI, check scheme/hostname/effective port and path; allow only internal paths or a required hostname allowlist. Do not simply check **contains("shop.example.com")**.

### 13.2. Userinfo easily misleads host checks

~~~text
https://trusted.example@other.example/path
~~~

In this URI, the real host is **other.example**, while **trusted.example** before `@` is userinfo. Code checking only a prefix **https://trusted.example** can allow it by mistake.

### 13.3. SSRF via automatic redirects

A backend wants to fetch a resource from an external URL:

~~~text
GET https://public.example.net/feed
  |
  | 302 Location: http://internal-service.local/admin
  v
GET http://internal-service.local/admin
~~~

If the backend only checks the first URL and then lets an HTTP client auto-follow every Location, it can access private network resources against policy (**Server-Side Request Forgery**).

Measures:

- Restrict scheme/port/host as needed.
- Validate **every post-redirect hop**, not just the initial URL.
- When needed, check the actual destination IP address connected to and DNS changes.
- Block access to private, loopback, link-local, or metadata addresses unless allowlisted.
- Cap redirect count and total duration.
- Do not let untrusted URLs influence internal requests carrying credentials.

It is not only 301/308 that cause SSRF; **302/307/303** can also shift targets if the client follows.

### 13.4. Authorization and Cookies across cross-origin redirects

Client calls:

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/private
~~~

Do not copy **Authorization**, API keys, Cookies, or secret headers verbatim from the first request to a different hostname merely because Location was received. Browsers and HTTP clients have their own credential and cookie-scope policies that must be understood before use.

Some HTTP clients strip certain credentials on cross-origin redirects; however, do not rely on vague assumptions if the application constructs requests or copies headers itself.

### 13.5. HSTS and downgrades

**HTTP Strict Transport Security (HSTS)** can help browsers avoid making HTTP connections to covered hosts. However, HSTS does not replace proper redirect and hostname design.

A Location from HTTPS to HTTP may be blocked/upgraded by the client per policy; never conclude **"this is just a temporary redirect so it's safe"**.

### 13.6. URL parameters containing sensitive data

~~~text
Location: /callback?token=secret
~~~

Tokens in URLs can be recorded in history, logs, telemetry, or related systems. **Percent-encoding does not turn a token into a secret**. Use an appropriate mechanism to transfer auth data and enforce protective logging policies.

### 13.7. Fragment inheritance when changing origin

If a browser opens **https://a.example/old#state** and receives **301 Location: https://b.example/new**, the fragment **#state** can be inherited by the user agent into the new URL.

Fragments are not automatically sent in the HTTP request target, yet scripts on the target page can read them. Do not put secrets in fragments assuming a redirect across hosts cannot expose them.

## 14. Spring MVC: Issuing the Right Redirect Status

Spring can construct clear responses via **ResponseEntity**. Choose the status by business semantics, not out of habit by returning **302** for every redirect.

### 14.1. Permanent GET redirect with 301

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DocumentationController {
    @GetMapping("/old-guide")
    public ResponseEntity<Void> oldGuide() {
        return ResponseEntity
            .status(HttpStatus.MOVED_PERMANENTLY)
            .location(URI.create("/guides/current"))
            .build();
    }
}
~~~

Illustrative response:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/current
~~~

Here the old route mainly serves GET documentation, so 301 can be suitable.

### 14.2. Permanent redirect preserving method with 308

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class VersionedOrderController {
    @PutMapping("/api/v1/orders/{id}")
    public ResponseEntity<Void> migrateUpdate(
        @org.springframework.web.bind.annotation.PathVariable("id")
        long id
    ) {
        URI target = URI.create("/api/v2/orders/" + id);
        return ResponseEntity
            .status(HttpStatus.PERMANENT_REDIRECT)
            .location(target)
            .build();
    }
}
~~~

This snippet illustrates selecting status **308** for PUT on a permanent URI move, excluding authorization, order existence checks, or business rules. In a real product, ensure the new endpoint understands the same request contract.

### 14.3. Temporary GET redirect with 302

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CampaignController {
    @GetMapping("/today-special")
    public ResponseEntity<Void> campaign() {
        return ResponseEntity
            .status(HttpStatus.FOUND)
            .location(URI.create("/campaigns/current"))
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

**302** states that the source URI remains the address clients should keep for future use. **CacheControl.noStore()** illustrates a policy against caching the redirect response; not every 302 needs no-store.

### 14.4. Temporary redirect preserving method with 307

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class UploadRedirectController {
    @PostMapping("/uploads")
    public ResponseEntity<Void> redirectUpload() {
        return ResponseEntity
            .status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create("/uploads-node-b"))
            .build();
    }
}
~~~

**307** preserves the method when the client follows. This is not evidence that an upload stream will replay automatically or that the new upload endpoint requires no separate authentication.

### 14.5. POST/Redirect/GET with 303

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutController {
    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout() {
        // Assume business logic successfully created the order.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/orders/123/receipt"))
            .build();
    }
}
~~~

A **303** response allows the client to view the result, typically via GET. This snippet only illustrates returning the response, not full transaction logic.

### 14.6. Redirect controllers should not hard-code upstream URLs

Wrong when the app is accessed only through a public gateway:

~~~java
URI.create("http://orders-service:8080/orders/43");
~~~

Better per public contract:

~~~java
URI.create("/v1/orders/43");
~~~

If an absolute URI must be created for callbacks/email links, use a configured public base URL and validate hostnames rather than trusting external client Host/X-Forwarded-Host headers.

### 14.7. ResponseEntity.created is not a redirect

~~~java
ResponseEntity.created(URI.create("/orders/123")).build();
~~~

This method produces **201 Created**, not 303 or 308. **An identical Location does not mean the statuses share the same semantics**.

## 15. Java HttpClient: Testing Redirect-Following Policies

**java.net.http.HttpClient** lets you control redirects and track response status/URI.

### 15.1. Disable automatic following: inspect the first response

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectFirstRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old-guide")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("URL: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(value -> {
                URI resolved = response.uri().resolve(value);
                System.out.println("Location: " + value);
                System.out.println("Resolved: " + resolved);
            });
    }
}
~~~

**Redirect.NEVER** causes the client to return the 3xx response to the application instead of sending a new request automatically. **URI.resolve()** only computes the target URI syntactically; it does **not** check whether the target URI is safe or allowed to be followed.

The example above **makes a network call if run**, though docs.example.com is only illustrative; there is no claim the endpoint exists or returns a specific code.

### 15.2. Enable automatic redirect following

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class FollowRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old-guide")
            )
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Response status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());

        response.previousResponse().ifPresent(previous -> {
            System.out.println(
                "Previous response status: " + previous.statusCode()
            );
            System.out.println(
                "Previous response URI: " + previous.uri()
            );
        });
    }
}
~~~

Policies:

| HttpClient.Redirect | Meaning |
|---|---|
| **NEVER** | Do not follow redirects automatically |
| **NORMAL** | Follow redirects per Java HttpClient policy; do not follow redirects from HTTPS down to HTTP |
| **ALWAYS** | Broader policy; still subject to client/protocol rules and limits |

**response.uri()** can be the final URI if the client followed redirects; **previousResponse()** lets you trace prior responses if redirects were followed. For POST requests or streaming bodies, check the exact behavior of your running Java version; do not assume it can replay all content.

### 15.3. URI.resolve does not know temporary vs. permanent

~~~java
import java.net.URI;

public class LocationResolution {
    public static void main(String[] args) {
        URI base = URI.create(
            "https://api.example.com/v1/orders/42?view=full"
        );

        System.out.println(base.resolve("/v2/orders/42"));
        // https://api.example.com/v2/orders/42

        System.out.println(base.resolve("../43"));
        // https://api.example.com/v1/43

        System.out.println(
            base.resolve("//orders.example.net/orders/42")
        );
        // https://orders.example.net/orders/42
    }
}
~~~

The result of **URI resolution** does not depend on whether the response is 301 or 307. **Status** governs redirect nature and method, whereas **Location** determines the target URI. Handle these two dimensions separately.

### 15.4. Handling multi-hop Location: each hop has its own base

~~~text
URI A: https://example.com/a/old
   301 Location: /b/

URI B: https://example.com/b/
   302 Location: item/42

URI C: https://example.com/b/item/42
~~~

The client must not use URI A to resolve Location from URI B's response.

### 15.5. What must a custom redirect client check?

Rather than reimplementing all of HttpClient, the manual control principles are:

1. Determine whether the response **is a redirect type that should be followed**.
2. Parse a valid Location and resolve it against the URI of the **immediately preceding request**.
3. Confirm the scheme/host/port and **connection address** comply with policy.
4. Determine the new method from the status, especially for POST and 303/307/308.
5. Do not copy credentials across origins arbitrarily.
6. Confirm the request body is replayable, if needed.
7. Cap hops, duration, and response size, and check for loops.
8. When fetching external URLs, guard against SSRF at every hop.

**Do not enable broad auto-follow in an application fetching user-supplied URLs** without proper SSRF controls.

## 16. Reverse Proxy: Nginx Example Distinguishing Permanent and Temporary

Nginx can generate redirects at the gateway layer. Illustrative example:

~~~nginx
server {
    listen 443 ssl;
    server_name docs.example.com;

    # Actual TLS certificates must be configured.
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location = /old-guide {
        return 301 /guides/current;
    }

    location = /beta-guide {
        return 302 /experiments/guide;
    }
}
~~~

In the example:

- **/old-guide** is announced as permanently moved to **/guides/current**.
- **/beta-guide** is announced as temporarily moved to **/experiments/guide**.
- Both Locations use public paths starting with **/**; when a server/proxy emits Location on the wire, verify the actual header value.

**This is not a complete production configuration.** Nginx also needs routing for the target resources, TLS, headers, caching policies, and corresponding security measures.

### 16.1. Changing only the status is insufficient when proxy behavior affects methods

If an old rule:

~~~text
POST /api/v1/orders -> 301 /api/v2/orders
~~~

is replaced with:

~~~text
POST /api/v1/orders -> 308 /api/v2/orders
~~~

then the server changed redirect semantics toward preserving POST. Yet older clients might not support 308, the body might not be replayable, and the new endpoint might require different auth or schema. **You must test end-to-end**, not just verify that the config compiles.

### 16.2. Temporary cache configuration

If a redirect depends on an experiment or upstream health, a **Cache-Control** directive restricting response storage may be needed. Header placement must match the proxy config context; do not assume every module/gateway automatically adds no-store to 302/307.

### 16.3. Avoid HTTPS redirect loops at the gateway

If Nginx receives HTTP from a load balancer that already terminated TLS, a rule relying on internal **$scheme** can misread the external scheme. Decisions to redirect to HTTPS must rely on topology and trusted metadata, not arbitrary client-sent X-Forwarded-Proto values.

## 17. Diagnosing Redirects with curl

### 17.1. View the first response

~~~bash
curl -v 'https://example.com/old'
~~~

If the server returns a redirect, verbose mode typically helps inspect **status and Location**. Do not assume curl follows all redirects by default; with auto-follow disabled, you can see the raw 301/302/307/308 response.

The example uses the documentation hostname **example.com**; there is no claim that **/old** exists or returns a redirect. Run against systems you are authorized to test.

### 17.2. Follow redirects and record each hop

~~~bash
curl -L -v --max-redirs 5 'https://example.com/old'
~~~

Options:

| Option | Meaning |
|---|---|
| **-L** / **--location** | Follow redirects per curl policy |
| **-v** / **--verbose** | Show connection info and HTTP messages |
| **--max-redirs 5** | Cap number of redirects |
| **-I** | Typically sends a HEAD request, not GET discarding the body |
| **-i** | Include response headers in output |

**Do not use curl -I to definitively prove POST/GET behavior**, because HEAD is a different method. Inspect the actual request line at each hop.

### 17.3. POST and curl -L: verify the actual method

~~~bash
curl -v \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42"}' \
  'https://example.com/orders'
~~~

When adding **-L**, curl's behavior with 301/302/303/307/308 depends on the status and flags. Do not use **-X POST** just to "force" the method and assume curl obeys redirects as intended; forcing the method can create a confusing trace when a redirect needs to switch to GET.

**Inspect every request:** method, path, Host/authority, and whether headers/body are resent. That is better evidence than the method implied by the initial command.

### 17.4. Do not share sensitive data in verbose logs

**-v** output and proxy logs can contain cookies, Authorization, tokens, or sensitive queries. Only save or share traces that have been redacted and protected under system policy.

## 18. Workflow for Deciding Status by Business Requirements

A decision workflow:

~~~text
Is the goal to direct the request to another URI?
   |
   +-- No: return another appropriate status (2xx/4xx/5xx/304...)
   |
   +-- Yes: Is the new URI a "see other" to view a result?
       |
       +-- Yes: consider 303
       |
       +-- No: Does the new URI permanently replace the old URI?
           |
           +-- Yes: must the method be guaranteed preserved?
           |        |
           |        +-- Yes: 308
           |        +-- No: 301 may be suitable
           |
           +-- No: must the method be guaranteed preserved?
                    |
                    +-- Yes: 307
                    +-- No: 302 may be suitable
~~~

This diagram guides reasoning and does not replace API contract constraints, client support, or body-replay risks.

### Four questions to document in API design

1. **Is the new target the long-term canonical URI?** If not, choose temporary.
2. **What method and body does the request have?** If the method must be preserved, prefer 307/308.
3. **Can clients follow the redirect and resend the body?** If not, choose another approach.
4. **Are caching and cross-origin redirects safe?** Check Location, credentials, TTL, and proxy layers.

## 19. Reading Errors Across Status, Location, Cache, and Connections

A redirect bug is often discovered when clients report "too many redirects", "page not found", "wrong method", or "authentication failed". Do not look at only one final response and guess the root cause.

### 19.1. Symptom table

| Symptom | Hypothesis to check |
|---|---|
| POST turned into GET | Server used 301/302/303; client followed permitted behavior of the status |
| PUT did not reach the new URI | Client does not auto-follow 307/308 or request body is not replayable |
| 301 still happens after server config change | Old redirect is still cached, or client remembered the new URI |
| Temporary redirect persisted too long | Cache-Control too long, misconfigured proxy/CDN cache, or users bookmarked target URL |
| Browser reports too many redirects | Two routes redirecting to each other, slash/scheme conflict, gateway TLS termination |
| Redirects to **orders-service:8080** | Backend generated absolute Location from internal upstream URI |
| Redirect 404 due to missing **/v1/** | Proxy stripped prefix while Location is an internal path |
| DNS error at new hop | Host in Location differs or does not exist in client's network |
| TLS error at new hop | Wrong certificate for target hostname, wrong HTTP/HTTPS, or wrong target port |
| CORS error after redirect | Browser Fetch policy and CORS of the new origin |
| Login cookie "vanishes" | Domain/Path/Secure/SameSite for target URL or origin change |
| Cache serves redirect to wrong user | Cache key/policy omits query, Vary, Authorization, or personal data |
| 304 treated as a new URL | Logic lumps all 3xx statuses into redirects without checking status |
| API client returns 308 instead of 200 | Client has auto-follow disabled, lacks support, or refuses to follow |
| Duplicate order created after retry | POST/replay logic and idempotency not designed properly |

### 19.2. Record every hop, not just the final URL

Example trace:

~~~text
Hop 1
  GET https://docs.example.com/old
  301 Moved Permanently
  Location: /guide/

Hop 2
  GET https://docs.example.com/guide/
  302 Found
  Location: /preview/guide

Hop 3
  GET https://docs.example.com/preview/guide
  200 OK
~~~

From this trace:

- There are **two redirect responses** and one final 200 response.
- The two statuses **301 and 302 are not equivalent**: hop 1 expresses a permanent canonical URI, hop 2 expresses a temporary location.
- If **/preview/guide** becomes permanent, merely changing 302 to 301 without checking caches/links can have unintended long-term effects.
- Clients may stop at hop 1 or 2 per policy; a final 200 response is not guaranteed if the client does not follow.

### 19.3. Standardize safe logging

A request trace should contain:

~~~text
request_id
timestamp
hop_index
request_method
request_target_uri
response_status
location_raw
location_resolved
cache_status / cache_control
upstream_status
duration
~~~

Do not log secrets such as Authorization, cookies, access tokens, URLs containing tokens, or request bodies with personal data in improper log sinks.

### 19.4. When to check the HTTP response vs. the network?

If the client **received 301/308**, an HTTP response arrived; inspect status, Location, and headers.

If the client **cannot resolve the new hostname**, the issue lies in DNS/connectivity for the next hop. If the **TLS handshake fails**, the new HTTP request may never have been sent successfully. If **404** comes back at the new URI, the error may be the route/resource rather than the redirect status being wrong.

**Errors at different layers produce different symptoms**; do not switch permanent to temporary just because you saw a 404 at the target.

### 19.5. Pre-release redirect checklist

1. Choose status based on **permanent/temporary** and **method semantics**.
2. Verify **Location** has a valid URI reference and intended target.
3. Verify query, path case, trailing slash, percent-encoding, and fragment.
4. Ensure the new URI exists or handles the request properly.
5. Test GET, HEAD, and all write methods in use.
6. For body streams, test client replay/non-follow behavior.
7. Test browser, mobile app, curl, and Java HTTP client within integration scope.
8. Check HTTPS, hostname, port, TLS certificate, and cookies of the target.
9. Check Authorization, CORS, origin, and sensitive data on host changes.
10. Set an appropriate cache policy for 3xx responses.
11. Check proxy forwarding/rewriting, public URLs, and avoid redirect loops.
12. Have monitoring, rollback, and old-URI maintenance plans for each client tier.

## 20. Exercises with Answers

### Exercise 1 — Permanent documentation URI change

A website permanently moves from **/help** to **/docs**, and requests are mainly GET. Is 301 or 302 more suitable?

**Answer:** **301 Moved Permanently** is usually better if the new URI is a permanent target. 308 can also be considered; choose 302 only when the old URI should remain primary and the new target is temporary.

### Exercise 2 — Moving a POST endpoint permanently

An API moves **POST /v1/orders** to **POST /v2/orders**; clients must preserve POST if following the redirect. Suitable code?

**Answer:** **308 Permanent Redirect**. 301 may cause some clients to switch POST to GET for historical compatibility.

### Exercise 3 — Temporary upload move

For a few hours, clients need to send **PUT /upload** to **/upload-node-b** without changing the method. Choose 302 or 307?

**Answer:** **307 Temporary Redirect**. It preserves the method when the client follows the redirect; also verify whether the body is replayable.

### Exercise 4 — One-week event page

Route **/event** points temporarily to **/event-weekend** for one week, then switches back. Permanent or temporary?

**Answer:** **Temporary** makes more sense because **/event** remains the long-term address clients should use later; 302 can be considered for GET.

### Exercise 5 — POST/Redirect/GET

The server received a POST creating an order and wants the browser to GET the receipt page. Should 307 or 303 be used?

**Answer:** **303 See Other**, because the goal is to view the result representation via a retrieval request, not replay POST.

### Exercise 6 — Permanent cache does not mean forever

A **308** response has **Cache-Control: max-age=3600**. Can we be sure the browser must cache 308 indefinitely?

**Answer:** **No.** max-age=3600 expresses 3,600 seconds of freshness per caching rules, not forever. Caching also depends on applicable conditions and client/cache policies.

### Exercise 7 — Can 302 be cached?

The server returns **302 Found** with **Cache-Control: public, max-age=120**. Can one say "302 is never cached"?

**Answer:** **No.** A 302 response can be cached when freshness metadata and HTTP conditions allow it.

### Exercise 8 — 307 with no-store

Why might a redirect based on upstream health need **Cache-Control: no-store**?

**Answer:** Because the target can change rapidly; you do not want caches to keep using the old location when upstream status changes. no-store is a directive about response storage, not a status type.

### Exercise 9 — Temporary lasting many days

An API uses 307 during a two-week experimental migration. Is it wrong just because "temporary" lasts 14 days?

**Answer:** **No.** Temporary describes that the source URI should still be used for future requests, not a limit of a few seconds.

### Exercise 10 — Permanent can still be changed later

The server returned 301 to a new URL. Can we claim administrators can never change routing again?

**Answer:** **No.** There is no physical immutability constraint, though clients/caches/crawlers may remember the redirect, making rollback complex.

### Exercise 11 — GET and method conversion

Why do learners sometimes fail to notice the difference between 301 and 308 on GET?

**Answer:** Because if the client follows the redirect, GET usually stays GET; the method-preservation difference matters more for POST and body-bearing methods. URI persistence and caching policies still need to be distinguished.

### Exercise 12 — POST via 302

An initial POST receives **302 Found** and a client sends GET to the target URI. Can we conclude the client definitely violated HTTP?

**Answer:** **No.** Historical compatibility permits user agents to switch POST to GET in 302 cases; if the server wants to keep POST, it must use 307.

### Exercise 13 — POST via 307

A POST with a request body receives **307**. Must the client replay the body if the stream can only be read once?

**Answer:** **No.** 307 preserves the method if followed, but the client can refuse or be unable to follow the redirect when the body is not replayable.

### Exercise 14 — Retries and double charges

An app makes a payment via POST and automatically replays after 307, without idempotency. What is the risk?

**Answer:** There is a risk of the operation being processed twice if the previous request's outcome was ambiguous. 307 does not guarantee deduplication; proper retry/idempotency contracts and transaction logic are required.

### Exercise 15 — Relative Location

Client calls **https://example.com/docs/old**, receiving **301 Location: /docs/new**. Target URI?

**Answer:** **https://example.com/docs/new**. A root-relative Location uses the scheme/authority of the original request URI.

### Exercise 16 — Trailing slash

With **Location: next**, what results do base **https://example.com/docs** and base **https://example.com/docs/** produce?

**Answer:** **https://example.com/next** and **https://example.com/docs/next**, respectively. The trailing slash changes the base directory for a relative reference.

### Exercise 17 — Query-only reference

Client calls **https://example.com/search?q=java&page=1**, receiving **302 Location: ?page=2**. Target URL?

**Answer:** **https://example.com/search?page=2**. The new query replaces the old query, without automatically keeping **q=java**.

### Exercise 18 — Network-path and origin

Base **https://api.example.com/a**, Location **//other.example.net/b**. Does the target URI keep the origin?

**Answer:** The URI is **https://other.example.net/b**. It does not keep the origin because the hostname differs, even though the HTTPS scheme is inherited.

### Exercise 19 — Inherited fragment

A browser opens **https://docs.example.com/old#setup**, receiving **308 Location: /new**. Fragment after redirect?

**Answer:** The user agent treats the target as **https://docs.example.com/new#setup** because the 3xx Location lacks a fragment. Fragments are not sent in the HTTP request target.

### Exercise 20 — Empty fragment

Does Location **/new#** inherit fragment **#setup** from the original URL?

**Answer:** **No.** It contains an explicit empty fragment, unlike **Location: /new** which lacks a fragment.

### Exercise 21 — Proxy and public path

Client calls **https://api.example.com/v1/orders/42**; internal backend returns **Location: /orders/43**. Which URL will the client request?

**Answer:** **https://api.example.com/orders/43**. This URL may lack the public **/v1** prefix; Location must be fixed per public contract rather than using the upstream URI as base.

### Exercise 22 — Redirect loop due to TLS termination

The browser accesses HTTPS, the proxy sends internal HTTP to the backend; the backend keeps returning 308 to the same HTTPS URL. What could be the cause?

**Answer:** The backend misinterprets the upstream HTTP leg's scheme as the public scheme, causing infinite redirects. Configure a trustworthy scheme source and where HTTPS redirects are enforced.

### Exercise 23 — 304

The client receives **304 Not Modified**. Should this be treated as a redirect to a new Location?

**Answer:** **No.** This is a conditional request/cache validation result, not a redirect to another resource.

### Exercise 24 — 201 Created

The server returns **201 Created** and **Location: /orders/123**. Must the client automatically follow the redirect?

**Answer:** **No.** 201 identifies the new resource, not a 3xx redirect status.

### Exercise 25 — Cross-origin credentials

Client calls an API with a Bearer token; server returns **302** to another hostname. Should the Authorization header be copied verbatim?

**Answer:** **No.** Cross-origin redirects must follow client credential policies; arbitrary copying can leak tokens.

### Exercise 26 — SSRF via Location

A backend fetches a public URL and gets a 302 to a private address. Is checking the first URL safe enough?

**Answer:** **Not yet.** Every new URL/hop and actual connection address must be checked under anti-SSRF policies.

### Exercise 27 — Open redirect with //

Parameter `next` equal to **//other.example.net/** is placed directly into Location. Is this always an internal path?

**Answer:** **No.** This is a network-path reference, which can lead to an external hostname after URI resolution.

### Exercise 28 — SEO and permanent

A website returns 301 from an old URL to a new URL. Can it guarantee all search engines immediately drop the old URL and transfer all rankings?

**Answer:** **No.** 301 is a signal of a permanent URI move; crawling/indexing/ranking still depend on search engines and many factors. Monitor actual data and official guidelines.

### Exercise 29 — Caching redirects vs. final content

A cache stores response **301 /old → /new**. Does that automatically mean it has cached response **200 for /new**?

**Answer:** **No.** They are two different responses and two different target URIs, each with its own metadata and caching conditions.

### Exercise 30 — Choosing status for four scenarios

Choose the most suitable status for each goal:

~~~text
A. Move a documentation GET permanently, with no special constraint on POST.
B. Move a POST API permanently and must preserve POST.
C. Shift a PUT API temporarily and must preserve PUT.
D. After a successful POST, need to GET the result page.
~~~

**Answer:** A → **301** (308 can also work); B → **308**; C → **307**; D → **303**. Always also consider body replay, caching, origin, and client support.

## 21. Summary

~~~text
                         Target URI
                           |
             +-------------+-------------+
             |                           |
      Permanent replacement       Temporary location
             |                           |
        Need to keep               Need to keep
          method?                    method?
          /   \                      /   \
        Yes    No                  Yes    No
        |       |                   |       |
       308     301                 307     302

Separately, if needing to "see another resource" after an action: consider 303
~~~

**301/308** indicate a **permanent** URI replacement relationship; **302/307** indicate the target URI is **temporary** and clients should continue recognizing the source URI as the address for future use. **307/308** require preserving the method if the client follows; **301/302** have historical compatibility permitting POST to turn into GET. **303** serves the case of viewing another resource and does not replace the two classification axes above.

When designing redirects, always verify **Location, target URI, method/body, cache, origin, credentials, TLS, and reverse proxies**. Permanent does not mean infinite caching; temporary does not mean existing for only a few seconds. A redirect with the right status can still fail if the target URI is unreachable, clients cannot follow, or system layers disagree on public vs. upstream URLs.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx group, 301/302/303/307/308, Location, method conversion, and fragment inheritance.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): heuristic freshness, Cache-Control, cache key, Vary, and caching 3xx responses.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, path/query, relative resolution, and dot-segment removal.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 request/response syntax and target.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and HTTP/2 semantics.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): origin/scheme information through proxies.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): web platform URL parsing and serialization.
- [Fetch Standard](https://fetch.spec.whatwg.org/): redirect handling and credentials/CORS in browsers.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect strategies of the Java HTTP client.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): resolving URI references.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): producing HTTP statuses/Locations in Spring MVC.
- [NGINX — Rewrite Module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): configuring return/redirect at reverse proxies.
- [curl manual](https://curl.se/docs/manpage.html): inspecting statuses, Location, and redirect chains.
