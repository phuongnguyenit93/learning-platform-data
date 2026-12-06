# Cache-Control Policies and the Difference Between `no-cache` and `no-store`

## 1. A Small Misunderstanding Can Cause a Big API Bug

An integration platform returns an order record to a partner app:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

The response includes status and shipping address:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-cache
ETag: "order-42-v7"

{
  "id": "ord_42",
  "status": "PAID",
  "shippingAddress": "12 Nguyen Van A"
}
~~~

The team sets **Cache-Control: no-cache** thinking it means **"no cache may store the order data."** Yet the standard meaning of **no-cache** in a response **does not forbid storage**: a cache may store the response if other conditions allow, and simply **must not reuse it for a subsequent request without successfully revalidating with the origin**.

If the actual goal is **to prevent HTTP caches from storing the response**, the right directive is **no-store**:

~~~http
Cache-Control: no-store
~~~

Confusing the two leads to two opposite classes of bugs:

- **Security:** sensitive data can linger in HTTP caches even though the team thought `no-cache` prohibited storage.
- **Performance:** rarely changing public resources can be forced into constant network revalidation when teams needlessly apply `no-cache`, forfeiting freshness caching.

This lesson, **"Cache-Control Policies and the Difference Between `no-cache` and `no-store`"**, belongs to the **Performance, Caching, and Resource Utilization** chapter of **INTEGRATION_API_FUNDAMENTALS**, helping you design caching as part of the **communication contract between systems**. That contract connects request-response, HTTP, data, security, reliability, performance, errors, and compatibility—not merely a speedup header.

**After this lesson, learners can:**

1. Distinguish **storing a response**, **reusing a response**, **freshness**, and **revalidation**.
2. Explain accurately how **Cache-Control: no-cache** differs from **Cache-Control: no-store** in both responses and requests.
3. Design policies using **private/public**, **max-age**, **s-maxage**, **must-revalidate**, **stale-while-revalidate**, and sensitive-data rules.
4. Trace **ETag → If-None-Match → 304 Not Modified** and decide when origin checks are needed.
5. Prevent leaks across browser/shared caches, CDNs, query strings, **Authorization**, cookies, **Vary**, and cache keys.
6. Coordinate caching with resource updates, invalidation, conditional requests, and backend outages.
7. Test policies using **curl**, OpenAPI, traces, and a practical scenario matrix.

> **Immediate takeaway:** In a response, **no-cache = may store, yet must revalidate before reuse**; **no-store = must not store the response in HTTP caches**.

## 2. Mental Model: Store, Reuse, Validate, and Expire

HTTP caching can occur at multiple layers:

~~~mermaid
flowchart LR
    C["Client / app"] --> B["Browser/private cache"]
    B --> E["CDN / edge/shared cache"]
    E --> G["API gateway/reverse proxy"]
    G --> O["Origin / API service"]
    O --> D["Database/downstream"]
~~~

Not every layer is always present or caches responses. A server-to-server API client might run an HTTP cache inside its SDK/proxy, whereas browsers run their own caches. A CDN can cache responses across vast numbers of distinct callers.

### 2.1. Store: May a Copy Be Retained?

**Store** is the decision to save a response or its components in an HTTP cache for later use. Storability depends on response directives, request directives, method, status code, authentication, cache implementation, and RFC 9111 rules.

**Cache-Control: no-store** in a response tells caches not to store that response; **Cache-Control: no-cache** does not impose that same storage ban.

### 2.2. Fresh: Can It Be Reused Without Contacting Origin?

A response can remain **fresh** for a specified duration. For example:

~~~http
Cache-Control: public, max-age=300
~~~

Under standard HTTP policy, caches can reuse a fresh response for matching requests **for up to 300 seconds of freshness lifetime** without contacting origin per request, unless request directives or other constraints demand otherwise.

### 2.3. Stale: Freshness Lifetime Has Elapsed

Once a response's age exceeds its freshness lifetime, it becomes **stale**. Some policies allow serving stale entries under tight bounds; others mandate validation first. **Stale** does not prove the body is wrong—only that the cache can no longer treat it as fresh under policy.

### 2.4. Revalidation: Asking Origin Whether the Stored Copy Is Still Valid

Clients/caches can issue a conditional request, such as:

~~~http
GET /v1/products/sku_42 HTTP/1.1
If-None-Match: "product-v7"
~~~

If the selected representation still matches, origin can respond:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-v7"
Cache-Control: public, max-age=300
~~~

The cache keeps the stored body and updates metadata per HTTP rules. If changed, origin returns the new representation, typically **200 OK** with a new ETag.

**Revalidation avoids re-sending large bodies**, yet still usually requires a round trip to origin or the next cache tier. Hence **no-cache** and a long **max-age** behave very differently for performance.

## 3. `Cache-Control` Applies to Both Requests and Responses

The same **Cache-Control** header appears in both directions, though not every directive applies identically.

| Context | Example | Issued By | Primary Intent |
| --- | --- | --- | --- |
| **Response** | Cache-Control: no-cache | Origin/API or response generator | Cache must validate before reusing stored response |
| **Response** | Cache-Control: no-store | Origin/API or response generator | Cache must not store this response |
| **Response** | Cache-Control: private | Origin/API | Shared caches must not store; private caches may |
| **Response** | Cache-Control: max-age=60 | Origin/API | Maximum 60-second freshness lifetime |
| **Request** | Cache-Control: no-cache | Client | Cache must not serve stored response without successful origin validation |
| **Request** | Cache-Control: no-store | Client | Cache must not store request and corresponding response |

Response policy must consider **both request and response**, plus intermediate cache configurations. A client request header cannot force origin to invent an unauthorized data policy.

### 3.1. Response Directives Are a Contract with Caches

An origin returning:

~~~http
Cache-Control: no-store
~~~

instructs compliant HTTP caches **not to store** the response. You must still verify that caches/CDNs honor the header rather than overriding or bypassing it against policy.

### 3.2. Request Directives Express How the Client Wants Caches to Behave

A client sending:

~~~http
Cache-Control: no-cache
~~~

asks intermediate/local caches **not to serve a stored response without successful validation**. Clients cannot use this directive to bypass authorization—permissions still apply.

### 3.3. Directives Are Not All-or-Nothing

A response can combine:

~~~http
Cache-Control: private, no-cache
~~~

Meaning: **shared caches must not store**, while **private caches may store** yet must **revalidate** before reuse.

Or:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Meaning: the response permits shared caching; private caches observe **max-age=60**, while shared caches apply **s-maxage=300** per rules.

**Never combine contradictory directives needlessly**, such as **no-store, public, max-age=3600**. Advertising freshness alongside a storage ban creates confusion, even if HTTP defines precedence.

## 4. Response `no-cache`: Storable, Yet Must Validate Before Reuse

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v12"
Content-Type: application/json

{"items":[{"sku":"p01","price":100}]}
~~~

**`no-cache` in a response** requires caches **not to use the stored response for a subsequent request without successful origin validation**. Caches may still **store** the body and metadata if other caching rules allow.

### 4.1. When Is `no-cache` Useful?

- Data can reside on user devices yet requires **freshness verification before each reuse**.
- Responses carry **ETag**/Last-Modified for efficient revalidation.
- You want to prevent cached bodies from being served unchecked for minutes.
- You want bandwidth savings on large, rarely changing bodies while accepting validation round trips.

### 4.2. Pairing with `ETag` Saves Body Bytes on Revalidation

First response:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v12"
Content-Type: application/json

{"items":[{"sku":"p01","price":100}]}
~~~

Next call, cache sends:

~~~http
GET /v1/catalog HTTP/1.1
If-None-Match: "catalog-v12"
~~~

If unchanged:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: no-cache
ETag: "catalog-v12"
~~~

The cache serves the previously stored body after **successful revalidation**. If changed, origin typically returns `200` with the new data and validator.

### 4.3. What If the Response Lacks `ETag`/`Last-Modified`?

`no-cache` **does not force the server to emit a validator**. Caches may still store it, yet without conditional validators they will contact origin and likely receive **`200` with the full body again**, incurring both round trip and payload transfer.

### 4.4. `no-cache` Does Not Mean "Use Old Copy When Offline"

If a cache cannot successfully validate with origin, **a `no-cache` response cannot be arbitrarily served offline**, unless another permitted mechanism/policy applies within standard bounds without conflict. Never promise "works offline from cache" merely because `no-cache` permits storage.

### 4.5. `no-cache` Does Not Automatically Protect Sensitive Data

If a private cache stored the body under `no-cache`, the body remains on disk/device or in app storage. For highly sensitive info requiring **no HTTP cache storage**, prefer **`no-store`**, while governing other storage mechanisms too.

## 5. Response `no-store`: Do Not Retain Response in HTTP Caches

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "accountId": "acct_42",
  "availableBalance": 1500000
}
~~~

**`no-store` in a response** directs HTTP caches **not to store any part of the response** and not to serve subsequent requests from cache. This fits sensitive responses that must never persist in HTTP caches.

### 5.1. Scenarios Where `no-store` Applies

- Personal/financial records that must stay out of HTTP caches.
- Auth responses containing credentials/tokens.
- Per-user secret responses.
- Sensitive documents/reports barred from shared and private HTTP caches.
- API error payloads containing sensitive context that intermediaries must not store.

### 5.2. `no-store` Does Not Erase All Traces Everywhere

**`no-store` governs only HTTP caching behavior**. It **does not guarantee**:

- Clearing data from application memory after receipt.
- Preventing screenshots, browser history, or OS swap files.
- Preventing server, CDN, proxy, or debug request/response logging.
- Stopping Service Workers or custom app caches outside standard HTTP cache compliance.
- Instantly purging copies **already stored under an older policy** before the header changed.
- Stopping authorized users from saving, exporting, or photographing displayed data.

Thus `no-store` is **one storage-risk reduction layer**—not a data-wiping mechanism or a substitute for TLS, authorization, or retention policies.

### 5.3. `no-store` Can Increase Load

When caches cannot retain responses, subsequent reads must fetch data afresh instead of reusing HTTP cached bodies. For high-traffic non-sensitive endpoints, applying `no-store` indiscriminately raises latency, bandwidth, CPU/DB, and downstream load.

### 5.4. Do Not Apply One Policy to Every Endpoint

A system can return **`no-store`** for transactional/secret endpoints and **`public, max-age=3600`** for public catalogs. The goal is protecting each data class appropriately, not making `no-store` a mindless default everywhere.

## 6. Comparing `no-cache` and `no-store` Criterion by Criterion

| Criterion | **Cache-Control: no-cache** | **Cache-Control: no-store** |
| --- | --- | --- |
| Can cache store the response? | **Yes**, if other conditions allow | **No**, for the response carrying this directive |
| Can cache reuse without contacting origin? | **No**, requires successful revalidation | **No**, because response is not stored |
| Can stored body be reused after `304`? | **Yes**, when validator and conditions hold | No for unstored responses |
| Saves payload via revalidation? | Can use ETag/`304` | Cannot reuse a body barred from storage |
| Round trip to origin on reuse? | Usually needs revalidation | Usually must re-fetch; non-HTTP-cache layers may differ |
| Can data persist inside HTTP cache? | **Yes** | Not stored per directive |
| Blocks logging, screenshots, app state? | **No** | **No** |
| Suitable for highly sensitive data? | Usually **insufficient** if storage must be prevented | Usually **more suitable**, paired with extra controls |
| Suitable for read-heavy, rarely changing data? | Usable, yet incurs validation calls | Usually wastes caching benefits |
| Are both identical ways to "disable cache"? | **No** | Bars HTTP caches from storing current response |

### 6.1. Short Decision Rule

If the question is **"May caches hold onto this data?"**, answer first with **`no-store` / `private` / `public`** based on sensitivity and sharing scope.

If the question is **"May caches reuse stored data without asking origin?"**, answer with **`no-cache`**, **`max-age`**, **`s-maxage`**, **`must-revalidate`**, and freshness rules.

### 6.2. A Common Counterexample

A team emits:

~~~http
Cache-Control: no-cache
~~~

and tells auditors "no copies exist in browser caches." That claim is **false**, because `no-cache` permits storage. To stop HTTP caches from storing the current response, use `no-store`—and also audit browser/app storage, logs, downloads, exports, and access controls.

## 7. Request `no-cache`: Requiring Validation Before Serving Stored Responses

A client can send:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Cache-Control: no-cache
~~~

Meaning: caches along the path **must not satisfy the request using a stored response without successful origin validation**. If the stored entry has an ETag, the cache can send a conditional request; without validators, it may fetch a full response.

### 7.1. Request `no-cache` Does Not Make Responses `no-store`

If origin returns:

~~~http
Cache-Control: public, max-age=600
~~~

that response **can still be stored** under its response policy, even though the specific request carried `no-cache` forcing validation before reusing older entries. Client `no-cache` **does not force origin to return `no-store`**.

### 7.2. Browser Refresh and Hard Reload

Reload and hard-reload actions make browsers emit varying request directives depending on browser and mode; **never assume uniform behavior across all browsers**. Inspect the **Network tab**, actual request headers, and response source (memory cache / disk cache / network / Service Worker / CDN).

### 7.3. Combining with Conditional GET

~~~http
GET /v1/catalog HTTP/1.1
Cache-Control: no-cache
If-None-Match: "catalog-v12"
~~~

If origin's current validator matches, it can return `304`; if changed, `200`. **`no-cache`** and **`If-None-Match`** solve related yet distinct concerns: the directive governs cache reuse, while the conditional header supplies the specific validator for origin evaluation.

## 8. Request `no-store`: Do Not Store Request or Corresponding Response

A client can send:

~~~http
GET /v1/accounts/me HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Cache-Control: no-store
~~~

With request `no-store`, HTTP caches **must not store any part of the request or its corresponding response**. This constrains the request—it does not replace the origin emitting response `no-store` properly.

### 8.1. Request `no-store` Does Not Purge Prior Caches

If an older response for the same URI was already stored, request `no-store` neither purges stored representations nor wipes pre-existing browser data. Dedicated invalidation/purge and data-retention mechanisms are needed to remove old entries.

### 8.2. Request `no-store` Does Not Automatically Force Origin Contact

Semantically, request `no-store` focuses on **not storing the request/response**, which shouldn't be conflated with request `no-cache` meaning **force revalidation before reuse**. When needing both properties on a request and supported by infra, both directives can be sent with their distinct meanings:

~~~http
Cache-Control: no-cache, no-store
~~~

Still, when you control the origin API, **response policies are paramount** for protecting server data.

### 8.3. Never Rely on Client Headers to Protect Data Across Callers

Other callers might omit request `no-store`. Never count on clients sending defensive headers to keep sensitive data out of caches. Origin itself must emit policies like **Cache-Control: no-store** for protected responses.

## 9. `private` and `public`: Who May Store?

### 9.1. `private` Does Not Mean `no-store`

~~~http
Cache-Control: private, max-age=60
~~~

**`private`** allows **private caches** (like the user's browser cache) to store under normal rules, while forbidding **shared caches**. During the 60-second freshness lifetime, the browser may reuse the response without contacting origin.

If the browser may store it yet must verify each reuse, use:

~~~http
Cache-Control: private, no-cache
~~~

If **not even private caches may store**, use:

~~~http
Cache-Control: no-store
~~~

### 9.2. `public` Permits Shared Cache Storage

~~~http
Cache-Control: public, max-age=300
~~~

This suits content **truly public and identical for every caller**. `public` also permits shared caching for certain responses that would otherwise be restricted by default; therefore **never slap `public` onto permissioned data casually**.

### 9.3. Responses with `Authorization` Need Extra Caution

Example:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token-user-a>
~~~

When the response carries user/tenant data, safer choices are typically:

~~~http
Cache-Control: private, no-cache
~~~

if **browser storage is allowed** with mandatory revalidation, or:

~~~http
Cache-Control: no-store
~~~

if **storage is disallowed**.

Under RFC 9111, **shared caches face restrictions on reusing responses for requests carrying `Authorization`** unless explicit response directives permit it under standard conditions (such as `public`, `s-maxage`, or `must-revalidate`). Never apply those directives carelessly, as they can accidentally enable shared caching of private data.

### 9.4. `public` Does Not Make a Resource Publicly Authorized

An API still enforces authentication and authorization when reached, regardless of `Cache-Control`. If a response holding **tenant A's data** enters a shared cache and serves tenant B, that is a severe data-boundary breach—saying "origin checks Authorization" is no excuse, because shared caches respond before reaching origin.

## 10. `max-age` and Freshness Lifetime

A response:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Date: Fri, 27 Nov 2026 10:00:00 GMT
ETag: "product-v7"

{"sku":"p01","price":100}
~~~

**`max-age=120`** grants a freshness lifetime in **seconds**. When the cache computes the response as fresh under HTTP age rules, it can reuse it without hitting origin, provided request constraints allow.

### 10.1. `max-age` Is Not a Guarantee That Bodies Are Deleted

Exceeding freshness lifetime **does not force caches to delete the body immediately**. Caches may keep the stored response in a stale state for revalidation or evict it later per storage policy. Thus **`max-age=0` is not `no-store`**.

### 10.2. `max-age=0` Is Not Strictly Identical to `no-cache`

~~~http
Cache-Control: max-age=0
~~~

sets freshness lifetime to 0: the response becomes stale almost immediately upon receipt and requires revalidation or policy-compliant stale handling before reuse. Yet **`no-cache`** explicitly mandates successful validation before serving the stored response—**not merely zeroing freshness age**.

Edge cases around response age or configs can produce subtle differences between the two. When mandatory revalidation is intended, write **`no-cache`** explicitly rather than relying on `max-age=0`.

### 10.3. Default Freshness and Heuristic Caching

When a response lacks explicit `max-age`/`Expires`, HTTP caches may sometimes compute **heuristic freshness** for eligible methods and statuses per spec. Never assume **"missing `Cache-Control` guarantees zero caching."**

Statuses such as **`200`**, **`301`**, and **`404`** can be heuristically cacheable under defined conditions. For predictable API behavior, always emit explicit `Cache-Control` instead of leaving behavior to heterogeneous cache heuristics.

### 10.4. URLs with Query Strings Can Still Be Cached

~~~http
GET /v1/products?category=books&page=2 HTTP/1.1
~~~

Query parameters do not automatically render responses "uncacheable" in modern HTTP. Design policy around data, auth, pagination, and cache keys. Avoid the trick of appending **`?timestamp=random`** as a poor substitute for versioning/validators on large systems, as it fragments cache keys and destroys hit ratios.

## 11. `s-maxage`: Freshness for Shared Caches

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

- **Private caches** typically follow **`max-age=60`**.
- **Shared caches** apply **`s-maxage=300`** as freshness lifetime per directive rules.

**`s-maxage`** overrides `max-age`/`Expires` in shared caches and carries additional revalidation implications in shared environments. Understand when it applies and check for conflicts with `no-store`/`private`.

### 11.1. Why Separate Browser and CDN TTLs?

Suppose a product catalog updates every few minutes:

- Browsers want fairly fresh views: **60 seconds**.
- CDNs tolerate **300 seconds** to absorb traffic off origin.
- The API supplies ETags so CDNs revalidate once stale.

This favors performance and origin offload, yet requires assessing **acceptable staleness**. For checkout prices, stock, or user permissions, 5 minutes of lag may be unacceptable.

### 11.2. Having `s-maxage` Does Not Make Caching Safe

If responses are personalized per user, letting shared caches store them via `s-maxage` is dangerous. One bad cache key or ignored `Authorization` causes leaks. **Never use shared caching for private data unless partitioning, auth, and security are proven.**

## 12. `must-revalidate`, `proxy-revalidate`, and `immutable`

### 12.1. `must-revalidate` Restricts Serving Stale

~~~http
Cache-Control: public, max-age=60, must-revalidate
~~~

Once stale, caches **must not reuse the response without successful origin revalidation** per HTTP semantics. This is vital when expired data is unacceptable even during network or origin outages.

### 12.2. `proxy-revalidate` Targets Shared Caches

~~~http
Cache-Control: public, max-age=60, proxy-revalidate
~~~

This focuses the stale-revalidation requirement on **shared caches**. Since `s-maxage` and related rules often impose similar constraints, avoid stacking redundant directives that obscure real behavior.

### 12.3. `immutable` Optimizes Unchanging Versioned URLs

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Fits versioned static assets like **/assets/app.7e3c9.js** whose content at that exact URL never changes. **`immutable`** (RFC 8246) advises caches to skip unnecessary conditional revalidations during freshness lifetime.

**Never use `immutable`** on **/v1/orders/ord_42** or **/v1/prices/current** if contents can mutate at the same URI.

### 12.4. Long `max-age` Differs from an Immutability Contract

Putting a 1-year `max-age` on a mutable URI traps clients on stale copies indefinitely. Use content-hashed/versioned URLs for immutable assets and publish new URIs on deploy rather than hoping to purge every device cache.

## 13. `ETag`, `If-None-Match`, and `304 Not Modified`

### 13.1. `ETag` Is a Validator, Not a Storage Policy

~~~http
ETag: "catalog-v12"
~~~

An `ETag` by itself **neither forces storage** nor defines freshness lifetime. It supplies a validator for origin to evaluate conditional requests.

### 13.2. Revalidation via ETag

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant H as HTTP Cache
    participant O as Origin API
    C->>H: GET /v1/catalog
    H->>O: GET (no stored copy)
    O-->>H: 200, ETag "v12", Cache-Control: no-cache
    H-->>C: 200 + body
    C->>H: GET /v1/catalog again
    H->>O: GET + If-None-Match "v12"
    O-->>H: 304 Not Modified + metadata
    H-->>C: Stored body after revalidation
~~~

Cache layers may process/rewrite conditional requests per spec; this diagram illustrates a typical flow.

### 13.3. `If-None-Match` and Weak Comparison on GET

A client/cache can send:

~~~http
GET /v1/catalog HTTP/1.1
If-None-Match: "catalog-v12"
~~~

For GET/HEAD, **`If-None-Match`** applies **weak comparison** to judge whether a representation is unchanged for reading/revalidation—unlike **`If-Match`**, which uses **strong comparison** to guard conditional writes.

### 13.4. `304` Carries No Representation Body

~~~http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:00:30 GMT
ETag: "catalog-v12"
Cache-Control: no-cache
Vary: Accept-Encoding
~~~

`304` confirms the read condition holds and **carries no new representation body**. Caches merge updated metadata into the stored entry per HTTP rules. Never treat **`304`**'s empty body as "empty catalog."

### 13.5. Clients Missing a Stored Body Must Handle `304` Differently

If a client manually sends `If-None-Match` after discarding its cached body, receiving `304` leaves it with nothing to render. It must reissue an **unconditional** GET to obtain the `200` full body.

### 13.6. If ETag Changes, Origin Returns a Fresh `200`

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v13"
Content-Type: application/json

{"items":[{"sku":"p01","price":110}]}
~~~

Caches replace the stored representation/metadata and serve the new body if policy allows. Never keep serving v12 once origin returned v13.

## 14. `Last-Modified` and `If-Modified-Since`

APIs can also emit time-based validators:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 10:00:00 GMT
Cache-Control: no-cache
Content-Type: application/json

{"sku":"p01","price":100}
~~~

Clients/caches revalidate with:

~~~http
GET /v1/products/p01 HTTP/1.1
If-Modified-Since: Fri, 27 Nov 2026 10:00:00 GMT
~~~

If valid for GET/HEAD, origin can return `304`. However, HTTP timestamps have **one-second resolution**, making **two updates within the same second** indistinguishable. For fast-changing representations, **`ETag`** is usually a better validator.

### 14.1. When Both `ETag` and `Last-Modified` Are Present

Conditional requests may carry both `If-None-Match` and `If-Modified-Since`. Under HTTP semantics, **`If-None-Match` takes precedence**—origin must not evaluate them in reverse order and emit a bogus `304`.

### 14.2. Do Not Confuse Conditional Reads with Conditional Writes

- **`If-None-Match`** on GET/HEAD + **`304`**: optimize reads/revalidation.
- **`If-Match`** on PATCH/PUT + **`412`**: protect writes against stale versions.
- **`Cache-Control: no-cache`**: reuse validation rule for caches; does not stop lost updates.
- **`Cache-Control: no-store`**: bars response storage; does not block concurrent writes.

These mechanisms complement each other yet **never replace one another**.

## 15. `Date`, `Age`, `Expires`, and Determining Freshness

Given a response:

~~~http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=300
ETag: "p01-v7"
~~~

When storing a response, a cache computes its **current age** rather than naively subtracting **`Date` from local `now`**. RFC 9111 defines age calculation factoring **`Date`**, **`Age`**, request-response delay, and resident time in cache.

### 15.1. `Age` in Responses

A CDN may return:

~~~http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:00:00 GMT
Age: 120
Cache-Control: public, max-age=300
ETag: "p01-v7"
~~~

**`Age: 120`** reports estimated age in **seconds** per HTTP age calculation. Downstream caches must accumulate age rather than treating a response received from a CDN as "0 seconds old."

In a simplified case without extra delays, a 300s freshness lifetime minus 120s age leaves ~180s freshness. Remember this is an **illustrative estimate**, not a replacement for the standard protocol algorithm.

### 15.2. `Expires` Is the Older Timestamp Form

~~~http
Expires: Fri, 27 Nov 2026 10:05:00 GMT
~~~

**`Expires`** gives an explicit expiration timestamp. Under HTTP rules, **`max-age`** overrides `Expires` when both appear. Some systems emit both for legacy compatibility; avoid contradictory values.

### 15.3. Never Compute Expiry Using User Local Timezones

HTTP-dates always use GMT in standard format. **`Cache-Control: max-age=300`** is 300 seconds independent of user timezone. Apps using wrong local wall-clocks miscompute expiry; rely on compliant HTTP cache `Age`/`Date` handling and synchronized system clocks.

### 15.4. Separate Cache TTLs from Business TTLs

- **HTTP freshness TTL:** how long a stored HTTP response counts as fresh.
- **Session/token TTL:** how long an access token/session stays valid.
- **Business data TTL:** how long a temporary quote or resource stays valid in business logic.
- **Application cache TTL:** DB/service/SDK internal cache lifetimes with separate rules.

Setting HTTP `max-age` longer than credential lifetimes can expose stale private data or bypass checks in poorly designed flows. Never assume **`Cache-Control`** replaces authentication checks.

## 16. Cache Keys and `Vary`: Same URL Does Not Guarantee Same Response

HTTP caches typically match stored responses by URI and representation-selection axes, including request headers listed in **`Vary`** and cache-specific rules.

Example:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Vary: Accept-Language
Content-Type: application/json

{"message":"Xin chào"}
~~~

If another request sends:

~~~http
GET /v1/help HTTP/1.1
Accept-Language: en-US
~~~

the cache must inspect **`Accept-Language`** before reusing the Vietnamese response. Otherwise callers get the wrong language on the same URL.

### 16.1. Common `Vary` Dimensions

| Request Header / Trait | Example | Risk If Cache Key Ignores It |
| --- | --- | --- |
| **`Accept-Encoding`** | gzip vs. identity | Serves unreadable compressed bytes |
| **`Accept-Language`** | vi vs. en | Serves wrong language |
| **`Accept`** | application/json vs. application/xml | Serves wrong media type |
| **URI filters** | status=PAID vs. CANCELLED | Merges different query results |
| **`Authorization`/cookies** | Callers with different permissions | **Cross-user/cross-tenant leak** if mis-cached |

Separate the two groups: **query parameters** already belong to the target URI/cache key, whereas **`Vary`** lists **request header fields** affecting representation selection. Never pointlessly put query params like `status` into `Vary`.

### 16.2. `Vary: *` Prevents Reuse for Subsequent Requests

~~~http
Vary: *
~~~

In HTTP semantics, `*` signals that caches cannot match future requests using listed headers. It has niche uses yet **never replaces `no-store`** when storage must be prohibited—never treat `Vary: *` as data erasure.

### 16.3. `Vary: Authorization`/`Cookie` Is Not Guaranteed Protection

Shared caches may be misconfigured to ignore headers, mis-key entries, or fail to honor every `Vary` rule. For user/tenant-sensitive data, prefer **`private`** or **`no-store`**, unless a partitioned, authorized shared-cache design has been thoroughly proven.

### 16.4. URL Canonicalization Can Collide or Split Wrongly

Two URIs:

~~~text
/v1/products?category=books&page=2
/v1/products?page=2&category=books
~~~

may share application meaning while caches treat them distinctly unless canonicalized. Conversely, **`customerId=A`** and **`customerId=B`** must never collapse onto one cache key when outputs differ.

Normalization rules must respect duplicate params, case sensitivity of IDs, percent encoding, and meaningful parameter order—never blindly sort/lowercase strings assuming safety.

## 17. Authorization, Cookies, and Multi-Tenant Data: Boundaries to Guard

### 17.1. Personalized Data Should Default to Caution

A response like:

~~~http
GET /v1/accounts/me HTTP/1.1
Authorization: Bearer <token-user-a>
~~~

returns caller-specific account info. If origin replies:

~~~http
Cache-Control: public, max-age=600
~~~

and a shared cache omits user identity from keys, caller B gets A's response—a severe breach even when origin properly authorizes requests that actually reach it.

### 17.2. Shared Caches and `Authorization` Under RFC 9111

RFC 9111 restricts shared caches from reusing responses for requests containing **`Authorization`**, unless specific response directives explicitly allow it. Directives such as **`public`**, **`s-maxage`**, or **`must-revalidate`** alter shared-cache reusability under defined standard conditions.

Design consequences:

- **Never put `public` or `s-maxage`** on per-user responses by default.
- **Never assume `Authorization` makes caching impossible**, skipping CDN config tests.
- For sensitive responses, emit **`private`** or **`no-store`** matching acceptable retention.
- Use **cache key partitioning** only with proven designs, never putting raw tokens unguarded into key names.

### 17.3. Cookies Are Not a Standard Storage Ban

Having **`Set-Cookie`** in a response or **`Cookie`** in a request **does not automatically impose an absolute HTTP caching ban** across all implementations. Caches may have custom heuristics, yet never rely on cookies as a security boundary.

For personalized responses, set explicit `Cache-Control` and test every layer.

### 17.4. Private Caches Still Store Data

**`Cache-Control: private`** blocks shared caches yet permits browser/private storage. On shared devices or for highly sensitive info, `private` can be insufficient—use **`no-store`** if policy forbids device HTTP caching too.

### 17.5. Permissions Revoked Between Two Reads

If a user loses read access to `ord_42` while the browser holds a fresh **`private, max-age=600`** response, the browser can reuse its cached body without contacting origin. The API cannot remotely "recall" already-delivered fresh bytes merely by updating server permissions.

When every read must re-check authorization over HTTP, use **`private, no-cache`** or **`no-store`**. Even then, **previously viewed data** cannot be erased from memory, screenshots, local exports, or logs via HTTP headers.

## 18. CDNs, Reverse Proxies, and Header Overrides

CDNs can obey origin `Cache-Control` or enforce custom **edge caching rules**. Some stacks use **`Surrogate-Control`**, **`CDN-Cache-Control`**, or vendor settings to separate edge TTLs from client TTLs.

### 18.1. Distinguish Public HTTP Policy from Infrastructure Config

Example of a clear policy:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Encoding
~~~

Here shared caches get a longer freshness window than private caches. When using vendor-specific headers, ensure they **never accidentally override `no-store`/`private` on sensitive data**.

### 18.2. Can a CDN Ignore Directives?

Compliant HTTP caches must honor applicable directives. Yet "force cache everything" rules or custom reverse proxies can break those boundaries. Practically, **test end-to-end** through your deployed stack rather than inspecting origin headers alone and assuming data is safe.

### 18.3. `Cache-Control: no-store` Does Not Purge Old Edge Entries

Suppose origin previously emitted:

~~~http
Cache-Control: public, max-age=86400
~~~

and the CDN stored a flawed entry. A new deploy switches to:

~~~http
Cache-Control: no-store
~~~

**Changing origin headers alone does not make caches holding fresh old entries immediately contact origin to see the new header.** Purge/invalidate old cache entries, rotate versioned URLs where suitable, or wait out existing freshness per infrastructure rules.

### 18.4. Per-Layer Header Debugging

When permitted in test environments, inspect:

~~~http
Age: 42
Via: 1.1 proxy.example.test
Cache-Control: public, max-age=300
ETag: "catalog-v12"
~~~

**`Age`** and **`Via`** offer clues about caches/proxies, yet do not prove full compliance everywhere. Headers like **`X-Cache: HIT`** or **`CF-Cache-Status`** are vendor-specific; interpret them per your provider's docs, never as mandatory HTTP standards.

### 18.5. Diagnosing Browser vs. CDN Separately

If the browser serves locally, requests **never reach the CDN**. If the browser revalidates, requests hit the CDN, which still enforces request `no-cache` and policy. Measure separately:

- Browser memory/disk cache.
- Service Worker / app caches if used.
- CDN/edge cache.
- Reverse proxy/gateway.
- Application/DB caches.

Never blame solely the browser or solely the CDN for "origin saw no request" without traces.

## 19. Sample `Cache-Control` Policies by Endpoint Type

These suggestions are **examples to verify against real data and risk policies**, not universal defaults.

| Endpoint / Content Type | Example Header | Rationale |
| --- | --- | --- |
| Content-hashed static asset | **`public, max-age=31536000, immutable`** | Content at URI is guaranteed immutable |
| Public product catalog | **`public, max-age=120, s-maxage=300`** | Bounded staleness accepted to cut origin load |
| Public notice needing check every read | **`no-cache`** + ETag | Allows storing body, enforces revalidation per reuse |
| User profile allowed in private cache | **`private, no-cache`** + ETag | No shared cache; browser stores yet revalidates |
| Highly sensitive account info | **`no-store`** | Bars HTTP caches from storing response |
| Responses holding access/refresh tokens | **`no-store`** | Prevents caches retaining credentials |
| Order creation output containing PII | **`no-store`** | Avoids storing sensitive representation |
| Tenant-scoped private list | **`private, no-cache`** or **`no-store`** | Depends on whether private device retention is allowed |
| Personalized job status endpoint | **`private, no-cache`** or **`no-store`** | Prevents wrong-permission/state reuse; fits UI needs |
| Versioned public documentation | **`public, max-age=600`** or longer | Offloads rarely changing content |
| Error payload with sensitive details | **`no-store`** | Avoids caching error context |

### 19.1. Example Public Catalog GET

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=120, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Encoding

{"items":[{"sku":"p01","name":"Laptop Sleeve"}]}
~~~

Use `public` only when caller-independent or when infrastructure enforces verified partitioning/policies.

### 19.2. Example Profile GET Allowing Private Storage with Revalidation

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "profile-42-v5"

{"displayName":"Minh","locale":"vi-VN"}
~~~

**Private caches may keep** the response; unsuitable if policy forbids storing profiles on user devices.

### 19.3. Example Sensitive Transaction GET

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"transactionId":"tx_42","amount":1500000,"currency":"VND"}
~~~

Do not emit ETags intending to reuse HTTP cached bodies here. However, servers can still provide ETags for **conditional writes / OCC** if business workflows need them; `no-store` does not forbid supplying validators.

### 19.4. Example Token Response

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 900
}
~~~

For responses returning credentials, **`no-store`** is appropriate—paired with TLS, secure client secret handling, log redaction, and session lifecycle controls.

### 19.5. API Errors Need Cache Policies Too

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Insufficient access permissions",
  "status": 403
}
~~~

Never shared-cache user A's authorization error and return it to user B. Besides 403, statuses like **`404`** are cacheable under RFC conditions; set deliberate error policies whenever responses depend on caller permissions.

## 20. `POST`, `PUT`, `PATCH`, `DELETE`, and Invalidation

### 20.1. Caching Optimizes Safe Reads, Not All Mutations

HTTP caching primarily reuses safe responses like GET/HEAD. Some POST responses are cacheable under strict spec conditions and metadata, yet **never assume all POSTs are automatically cached or uncached** without checking semantics and policy.

More critically for mutable APIs: when mutations occur, affected cached representations must be invalidated/revalidated properly.

### 20.2. Updating an Item Can Leave List Caches Stale

Suppose:

~~~http
GET /v1/products?category=books HTTP/1.1
Cache-Control: public, max-age=300
~~~

Followed by:

~~~http
PATCH /v1/products/p01 HTTP/1.1
Content-Type: application/merge-patch+json

{"price":110}
~~~

Even after `200`, caches holding **`/v1/products?category=books`** do not automatically know the list was affected. You need:

- **Purge/invalidate** related keys in CDNs/app caches.
- Short TTLs when exact invalidation isn't feasible.
- Versioned collection keys or watermarked data.
- ETag revalidation once stale.
- Event/update invalidation pipelines with race protection.

### 20.3. HTTP Unsafe-Method Invalidation Has Limits

RFC 9111 defines cache invalidation on non-error responses to unsafe methods for target URIs and limited related URIs. Yet **there is no guarantee all query variants, lists, search indexes, and application caches clear automatically**. Caches span multiple services/layers, demanding explicit domain invalidation.

### 20.4. Short TTLs Do Not Solve Strict Consistency Needs

If a payment API requires balances right after a transfer to reflect the new amount accurately, 30-second staleness fails the requirement. Read authoritative sources, use ledger/transaction consistency, and emit `no-store` rather than hoping short TTLs guarantee correctness.

### 20.5. Cache Compatibility When Schemas Evolve

When adding fields or changing representations, older cached `200` responses can linger until freshness expires. Manage API versions, content negotiation, `Vary`, validators, and TTLs cleanly. For breaking changes, never assume deploying a new backend instantaneously flips every cached copy across the internet.

## 21. Controlled Stale Serving: `stale-while-revalidate` and `stale-if-error`

Beyond core RFC 9111 directives, **RFC 5861** defines two response directives:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30
~~~

and:

~~~http
Cache-Control: public, max-age=60, stale-if-error=120
~~~

These improve availability/latency in specific scenarios when caches support them and policies align.

### 21.1. `stale-while-revalidate`

After 60 seconds fresh, supporting caches can **serve stale for up to 30 extra seconds** per the extension while revalidating asynchronously. This lowers user latency yet extends the published staleness window past `max-age`.

### 21.2. `stale-if-error`

On qualifying origin errors, supporting caches can serve stale within `stale-if-error` instead of failing immediately. Helpful for public catalogs, dangerous for permissions, balances, strict stock checks, or responses holding secrets.

### 21.3. Never Use Stale Extensions to Bypass `no-store` or Strong Consistency

**`no-store`** forbids HTTP response storage; stale extensions never make sensitive responses cacheable. **`no-cache`/`must-revalidate`** mandate validation / forbid unchecked stale reuse, so avoid combining them with stale directives in contradictory ways outside RFC rules.

### 21.4. Origin Errors Are Not Blank Permission to Serve Stale

If origin returns **`401`/`403`** because permissions changed, never substitute a stale body as though access still held. Shared caches must never cross authorization boundaries when serving stale. Distinguish **5xx/transient outages** from revoked permissions, deletions, or non-disclosable data policies.

### 21.5. Verifying Stale Behavior

Tests should differentiate:

- Fresh response.
- Newly stale with healthy origin.
- Newly stale with failing origin.
- Past stale window.
- Responses with `no-cache` / `must-revalidate` / `no-store`.
- Requests carrying `Cache-Control: no-cache`.
- Different clients/tenants.

Do not check only "did it return 200?": verify **which body version arrived, its `Age`, and whether policy permitted serving it**.

## 22. Caching During Dependency Failures: Reliability vs. Correctness

A public catalog reader may prioritize availability using `stale-if-error`. A permission or balance reader must prioritize correctness and fail rather than serving unverified stale data.

### 22.1. Three Common Priority Tiers

| Data Class | Priority | Common Fit |
| --- | --- | --- |
| Immutable versioned assets | Unchanging at URI | Long TTL and `immutable` |
| Public catalog | Bounded staleness acceptable | `max-age`, `s-maxage`, optionally `stale-if-error` |
| Auth/account-sensitive | Accurate access & no retention | `private`/`no-cache` or `no-store` per policy |
| Live quotas/balances | Never decide business ops on stale | Authoritative reads/validation, usually `no-store` |
| Near-real-time analytics | Documented lag acceptable | Short `max-age`/ETag and source timestamp |
| Financial exports | Authoritative snapshot needed | Async export/ledger consistency, separate cache policy |

### 22.2. Do Not Mistake Cache Hits for Origin Health

Clients can receive `200` from cache hits while origin returns `503`. That may be desired for public catalogs, yet APIs reporting live operational status need separate policies and telemetry so origin failures aren't masked.

### 22.3. Telling Clients "How Fresh Is This Data?"

Where staleness is acceptable, expose business fields like **`dataAsOf`** or **`lastUpdatedAt`** alongside headers. Ensure the field genuinely records when data was computed—not defaulting to HTTP `Date` or client receipt time.

Example:

~~~json
{
  "dataAsOf": "2026-11-27T09:55:00Z",
  "items": [
    {"sku":"p01","available":true}
  ]
}
~~~

### 22.4. Never Abuse Stale Responses to Bypass Security

A cached entitlement/user profile response must never count as a "still-valid access grant" merely because a cache retains the body. Authorization must be enforced at an authoritative layer aligned with token lifecycles and policy.

## 23. Caching Security: `no-store` Matters, Yet Isn't Enough

### 23.1. HTTP Caching Does Not Replace TLS or Authorization

Regardless of `Cache-Control`, enforce TLS in transit, authenticate callers, check tenant/resource ownership, and scope returned fields. **`no-store` cannot fix BOLA/IDOR bugs** if the API itself returns another tenant's records.

### 23.2. Blocking Cache Storage Does Not Block Logging

A reverse proxy can still log **full response bodies** or **full request URLs**. `Cache-Control` does not govern access logs, APM traces, screenshots, crash dumps, or database backups.

When responses carry credentials/PII:

- Redact `Authorization`/`Cookie`/`Set-Cookie` and sensitive bodies.
- Restrict access to logs/traces.
- Enforce retention and auditing.
- Never place raw tokens in cache keys or metric labels.
- Audit gateway error/fallback responses, not just `200` paths.

### 23.3. Cache Poisoning and Query Normalization

Callers can exploit cache keys omitting headers or parameters that influence responses to **poison cached representations**—e.g., `Host`, `Origin`, locale, content negotiation, or tenant routing headers when keys/`Vary` are misconfigured.

Never shared-cache responses relying on untrusted headers absent from cache keys; lock down host/header canonicalization, trust forwarding headers only from trusted proxies, and partition caches explicitly.

### 23.4. Path-Based Cache Deception

A CDN rule saying "publicly cache every URL ending in `.css`" can be exploited if an app serves private user data on rewritten paths with fake suffixes. Base caching on **actual response metadata**, route/resource policy, and safe CDN configs—never naive path-suffix regexes. Verify router vs. CDN path parsing and URL decoding consistency.

### 23.5. Cache Side Channels

Systems can leak info via cache hit/miss timing, `200`/`304`/`404` differences, or predictable metadata in ETags. Evaluate sensitive data against threat models; avoid leaking sequential IDs or internal user IDs inside validators needlessly.

### 23.6. Transitioning an Endpoint from `public` to `private`

If a formerly public endpoint becomes private, deploying the new header does not **evict existing CDN copies**. Plan explicit purges/invalidations, rotate URLs/versions where feasible, monitor propagation, and assess exposure of previously cached content.

## 24. Measuring Caching Performance Instead of Guessing TTLs

### 24.1. Essential Metrics

| Metric | Meaning |
| --- | --- |
| **Cache hit ratio** | Share of requests served from cache |
| **Byte hit ratio** | Share of transferred bytes served from cache |
| **Revalidation rate** | Share of conditional requests reaching next tier/origin |
| **`304`/`200` conditional split** | Validator still valid vs. representation changed |
| **Origin RPS** | Actual requests hitting origin |
| **Origin egress bytes** | Bandwidth leaving origin |
| **p50/p95/p99 latency** | Caller latency distribution |
| **Cache storage footprint** | Disk/RAM occupied by cache |
| **Eviction rate** | Rate of entries evicted before expiry |
| **Stale served count** | Responses served stale under policy |
| **Auth/cache segmentation failures** | Risk of cross-caller response reuse |
| **Invalidation lag** | Time from mutation until stale copies stop serving |
| **CDN/backend error rate** | Dependency health and resilience |

### 24.2. Typical Impact of Three Policies

- **`no-store`:** removes HTTP cache hits for that response; raises origin traffic if previously reused.
- **`no-cache` + ETag:** cuts body bytes via `304`s while retaining network revalidation calls.
- **`max-age=300`:** cuts both origin calls and body bytes while fresh, within a defined staleness window.

Measure caller counts, payload sizes, and mutation frequency. A static 1 MB body gains greatly from `304`; a static 200-byte body benefits primarily from `max-age` avoiding round trips.

### 24.3. High Hit Ratio Does Not Prove System Correctness

A 99% hit ratio is great for a static catalog yet catastrophic for per-user balances under a broken cache key. **Correctness, privacy, and authorization come first**; performance follows.

### 24.4. Set TTLs from Staleness Requirements

If product prices may lag at most 60 seconds, do not set shared `max-age=1800` without reliable invalidation. For immutable hashed URLs, a 1-year TTL fits cleanly. Ground thresholds in SLOs and business rules rather than copying configs from unrelated services.

## 25. Multi-Tier Policies: Right Cache at the Right Spot

### 25.1. One URI Can Pass Multiple Caches with Different TTLs

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant CDN as Shared CDN
    participant API as Origin API
    U->>CDN: GET /v1/catalog
    CDN->>API: Cache MISS, GET
    API-->>CDN: 200 + public, max-age=60, s-maxage=300
    CDN-->>U: 200 + body
    Note over U: Browser may reuse fresh for 60s
    Note over CDN: CDN may reuse fresh for 300s
    U->>CDN: GET after browser copy goes stale
    CDN-->>U: CDN HIT while fresh under shared policy
    Note over CDN: Origin not called every time browser re-checks
~~~

Account for **freshness at every layer** and **`Age` calculations**. Responses from a CDN already have non-zero age; browsers must not reset age to zero on receipt.

### 25.2. Application Caches Differ from HTTP Caching

Behind HTTP caches, a service may also use:

~~~text
GET /v1/catalog
  -> Redis application cache
  -> database
~~~

Redis **does not obey HTTP `Cache-Control` automatically** unless application code implements matching rules. A **`Cache-Control: no-store`** HTTP response can still be assembled from data cached inside an **application cache**, because they are separate tiers. If app caches hold PII or permissions, give them dedicated storage and invalidation policies.

### 25.3. Establish One Authoritative Configuration Source

If a service emits `no-store` yet a CDN rule forces 10-minute public caching, you have a **dangerous conflict**. Maintain a single route/representation policy catalog mapped consistently across gateways/CDNs and apps, backed by tests catching unintended overrides.

### 25.4. Policy Choices by Caller Profile

| Caller Profile | Appropriate Cache | What to Verify |
| --- | --- | --- |
| Browser reading public catalog | Browser + CDN | TTLs, ETag, `Vary`, freshness |
| Mobile app reading public content | SDK/local cache + CDN | App caches aren't governed solely by HTTP headers |
| Backend-to-backend reading public metadata | Shared/internal HTTP cache | Trust boundaries and invalidation |
| Browser reading user profile | Private browser cache or none | Does policy permit device retention of PII? |
| Service reading account balances | Usually skip HTTP caching or enforce strict freshness | Consistency and data sensitivity |
| Anonymous API traffic | CDN/edge for public responses | Never leak auth-specific URLs |

## 26. OpenAPI 3.1: Documenting Endpoint Cache Contracts

Abbreviated example:

~~~yaml
openapi: 3.1.0
info:
  title: Integration API Cache Policy
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Catalog:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items:
            type: object
            properties:
              sku:
                type: string
              name:
                type: string
    Account:
      type: object
      required: [accountId, availableBalance]
      properties:
        accountId:
          type: string
        availableBalance:
          type: integer
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
paths:
  /v1/catalog:
    get:
      summary: Public catalog, shared caching allowed
      x-example-cache-policy: public, max-age=60, s-maxage=300
      parameters:
        - in: header
          name: If-None-Match
          description: Previously received ETag for revalidation
          schema:
            type: string
      responses:
        '200':
          description: Current catalog
          headers:
            Cache-Control:
              description: >
                Example public, max-age=60, s-maxage=300.
                Exact lifetimes are service policy.
              schema:
                type: string
            ETag:
              description: Validator of the selected representation
              schema:
                type: string
            Vary:
              description: Request headers affecting representation
              schema:
                type: string
            Age:
              description: Response age provided by intermediate caches when present
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Catalog'
        '304':
          description: Validator matches; no representation body
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
        '503':
          description: Origin unavailable and no valid fallback
  /v1/accounts/me:
    get:
      summary: Protected account data
      security:
        - bearerAuth: []
      x-example-cache-policy: no-store
      responses:
        '200':
          description: Account data for authorized caller
          headers:
            Cache-Control:
              description: Cache-Control must include no-store
              schema:
                type: string
              example: no-store
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Account'
        '401':
          description: Authentication required
        '403':
          description: Insufficient permissions
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

### 26.1. What OpenAPI Can Publish

- Which endpoints are **publicly cacheable** vs. **`private`/`no-store`**.
- **`Cache-Control`**, **`ETag`**, **`Vary`**, **`Age`**, and **`304`** responses when supported.
- Conditional GET parameters like **`If-None-Match`**.
- Freshness rules by plan, route, or representation in descriptions.
- Security requirements signaling authenticated endpoints.

### 26.2. What OpenAPI Does Not Guarantee Automatically

- CDNs honoring `no-store`/`private`.
- Shared caches isolating tenants properly.
- ETags matching actual selected representations.
- Origin never sending wrong `304`s after body edits.
- Cache keys properly separating `Vary`/`Accept-Encoding`/`Authorization`.
- DB updates invalidating all dependent collection caches.
- App caches keeping sensitive data within policy.
- Clients honoring `RateLimit`/`Retry-After` and stale rules during outages.

**`x-example-cache-policy`** is an illustrative OpenAPI extension, not a required standard OAS field. Real deployments need contract tests and synchronized gateway/CDN configs, not docs alone.

## 27. Hands-on with `curl`: Inspecting Headers and Revalidation

**`api.example.test`** is an example domain. Practice against authorized staging/lab environments without ever putting live credentials into docs or logs.

### 27.1. Fetch Response Headers via GET

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/catalog'
~~~

Using **`-D -`** prints headers and **`-o /dev/null`** discards the body while still issuing a true **GET** (not HEAD), accurately testing GET caching rules.

### 27.2. Manual Conditional GET

Suppose you previously saw:

~~~http
ETag: "catalog-v12"
Cache-Control: no-cache
~~~

Send:

~~~bash
curl -i \
  -H 'If-None-Match: "catalog-v12"' \
  'https://api.example.test/v1/catalog'
~~~

If the current selected representation matches, you receive **`304 Not Modified`**; if changed, **`200 OK`** with the new body.

**Important note:** Standard `curl` **lacks a persistent HTTP response cache like a browser** to store and replay bodies. Sending `If-None-Match` manually verifies origin/intermediary conditional GET behavior; receiving `304` does not make `curl` print a previous body.

### 27.3. Force Revalidation from Request Side

~~~bash
curl -i \
  -H 'Cache-Control: no-cache' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/catalog'
~~~

This asks intermediate caches not to reuse stored responses without successful validation. It does not force origin to switch its response policy to `no-store`.

### 27.4. Testing Request `no-store`

~~~bash
curl -i \
  -H 'Cache-Control: no-store' \
  'https://api.example.test/v1/catalog'
~~~

Per HTTP caching semantics, caches must not store that request/response—yet never assume one `curl` call purges pre-existing cached entries.

### 27.5. Observing `Age` Across Two Reads

~~~bash
curl -sS -D - -o /dev/null 'https://api.example.test/v1/catalog'
curl -sS -D - -o /dev/null 'https://api.example.test/v1/catalog'
~~~

Behind a CDN, compare **`Date`**, **`Age`**, **`Cache-Control`**, **`ETag`**, and vendor HIT/MISS headers. **`Age`** may read the same if calls happen within a second or if layers strip it; absence of `Age` does not prove absence of caching.

### 27.6. Checking Private Data

For endpoints requiring `Authorization`, use test accounts and secure token injection. Policy tests should use two permitted test callers/tenants and verify:

- Personalized responses are never reused across callers by shared caches.
- Responses carry **`private`** or **`no-store`** per contract.
- Under `no-cache`, private client caches never reuse without revalidation.
- User A's signatures/ETags/auth never yield A's data to B.

**Never paste raw bearer tokens into command histories, logs, or test reports.**

### 27.7. Do Not Confuse DevTools "from memory cache" with Origin Policy

Browsers cache locally, Service Workers can intercept, and CDNs can HIT. Inspect **Network details**, **request headers**, **response headers**, cache sources, and origin traces rather than trusting a single "200 OK" line.

## 28. Matrix of 60 Caching Test Scenarios

Run tests across **multiple tiers**: origin, gateway/CDN, browser (or standard client cache), and authenticated business flows—never rely solely on unit tests checking one header.

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | First `no-cache` response | May be stored if other conditions allow |
| 2 | Second `no-cache` request when ETag unchanged | Cache revalidates before reuse, may get `304` |
| 3 | `no-cache` response when ETag changed | Origin returns fresh data; cache discards old body |
| 4 | `no-cache` response without validator | Cache contacts origin and may get `200` full body |
| 5 | `no-cache` response when origin unreachable | Stored unvalidated copy is not served arbitrarily |
| 6 | First `no-store` response | HTTP cache does not store response |
| 7 | Subsequent request after `no-store` | Forbidden body is never reused from cache |
| 8 | `no-store` response with ETag | Validator does not allow HTTP cache storage |
| 9 | `no-store` response containing token in body | Body unstored; logs also audited |
| 10 | Origin switches from `public` to `no-store` | Old cached entries are purged/invalidated |
| 11 | Request `no-cache` while stored entry is fresh | Still revalidates before reuse |
| 12 | Request `no-cache` with stale stored entry | Revalidation/response per policy |
| 13 | Request `no-store` with `public` response | Specific request/response not stored |
| 14 | Request `no-store` when cache holds old copy | Not treated as purging old entries |
| 15 | Request carrying both `no-cache` and `no-store` | Honors both distinct meanings |
| 16 | Response `private, max-age=60` in browser | Private cache stores and reuses while fresh |
| 17 | Response `private` through shared CDN | Shared cache does not store |
| 18 | Response `private, no-cache` | Private cache may store yet must validate |
| 19 | Caller-independent `public` response | Shared cache serves cleanly across requests |
| 20 | `public` response holding user auth data | Security test catches data-leak policy bug |
| 21 | Request with `Authorization`, origin omits permissive directives | Shared cache obeys RFC 9111 restrictions |
| 22 | Request with `Authorization`, origin sets `public` | Cached only if data is genuinely safe to share publicly |
| 23 | Request with `Cookie` + user-specific body | Policy does not rely on cookie to block caching |
| 24 | Users A and B hit same private URI | B never receives A's body |
| 25 | Two tenants hit same URI with different queries | Cache keys never collide |
| 26 | `Vary: Accept-Language`, vi and en | Representations stay separate |
| 27 | `Vary: Accept-Encoding`, gzip and identity | Content codings match caller |
| 28 | `Vary: Accept`, JSON and XML | Media types stay separate |
| 29 | `Vary: *` | Stored response never reused via normal matching |
| 30 | Reordered query parameters | Canonicalized per policy without semantic collision |
| 31 | Duplicate query params with special meaning | Cache key preserves query semantics |
| 32 | Response `public, max-age=300` | Reused while fresh when conditions allow |
| 33 | Response `max-age=0` | Not treated as `no-store` |
| 34 | `no-cache` vs. `max-age=0` | Semantics and revalidation differences verified |
| 35 | Shared response with `s-maxage` ≠ `max-age` | Correct TTL applied per cache type |
| 36 | `must-revalidate` when stale and origin down | Stale copy not served against policy |
| 37 | `proxy-revalidate` at shared cache | Shared cache revalidates when stale per directive |
| 38 | Content-hashed URL with `immutable` | Long TTL works; content updates use new URL |
| 39 | Mutable URL marked `immutable` | Regression test catches prolonged staleness |
| 40 | `Age` increases through shared caches | Freshness math accounts for elapsed age |
| 41 | `Date`/`Expires` and `max-age` coexist | Precedence and time math handled accurately |
| 42 | ETag revalidation `If-None-Match` matches | `304` with zero body |
| 43 | ETag changes | `200` with new body and validator |
| 44 | Weak ETag in GET `If-None-Match` | Weak comparison matches properly |
| 45 | `304` includes proper `Cache-Control`/ETag/`Vary` | Cache updates metadata accurately |
| 46 | Client gets `304` without stored body | Client falls back to unconditional GET |
| 47 | `Last-Modified` within same second of edits | Does not falsely assert freshness |
| 48 | `PATCH` item followed by `GET` list | Invalidation/TTL keeps staleness within SLO |
| 49 | `PUT`/`POST`/`DELETE` mutations | HTTP invalidation and app cache invalidation work |
| 50 | CDN rule forces `public` over `no-store` | Config test detects and blocks override |
| 51 | `stale-while-revalidate` inside window | Serves stale only when policy permits |
| 52 | `stale-if-error` on origin `503` | Public data falls back per policy |
| 53 | Origin returns `401`/`403` after permission revocation | Stale private body never served to caller |
| 54 | Permission-masked `404` for user A | Never shared-cached to affect user B |
| 55 | Logging/tracing under `no-store` | No tokens/PII leaked to logs |
| 56 | Browser DevTools vs. CDN headers | Separates browser HIT, CDN HIT, and origin |
| 57 | High traffic on public catalog | Hit ratio, origin egress, and p95 measured |
| 58 | Shared cache key with fake asset path | Defends against cache deception/poisoning |
| 59 | Full cache storage / eviction | Cache miss fallback works without wrong data |
| 60 | Changing `Cache-Control` policy on deploy | Purge/versioning/migration planned |

**Note:** These **60 scenarios** cover caching edge cases. Run tests in staging with at least two authorized test principals/tenants—never use live production sensitive data to prove leaks.

### 28.1. Origin vs. CDN Verification Test

Example test flow:

~~~text
Given:
  origin returns catalog version v7
  shared cache is configured public max-age=60

When:
  client GETs #1
  client GETs #2 within freshness window

Expect:
  v7 response body on both calls
  request #2 can be a CDN HIT
  origin RPS drops compared to all-MISS traffic

When:
  origin updates to v8 and TTL expires or cache invalidates

Expect:
  client stops seeing v7 within documented staleness bounds
  ETag/response headers reflect v8
~~~

**Never test only "body right at the start."** Test post-mutation, post-TTL, during origin errors, and across distinct callers.

### 28.2. Private Data Test

~~~text
Given:
  tenant A and tenant B both call GET /v1/accounts/me
  response must be no-store

When:
  A reads account A
  B reads account B through the same CDN/proxy

Expect:
  B never sees account A
  shared cache stores neither A's nor B's body
  browser cache honors policy not storing the response
  errors/responses/logs contain no raw tokens
~~~

If the policy were **`private, no-cache`**, "browser does not keep response" **would no longer hold**; you would test **private storage permitted, reuse requires validation**. That is the core difference between `no-cache` and `no-store`.

### 28.3. Fault Injection Tests

- High origin latency or `503`.
- CDN cache eviction or origin disconnect.
- Request `no-cache` against a fresh cache entry.
- Permissions revoked between two reads.
- Service Worker serving from app-managed storage.
- Gateway rewriting `Cache-Control` or stripping headers on `304`.
- ETag changing while `Last-Modified` stays within the same second.
- New schema version while stale entries remain cached.
- Multi-POP/multi-region invalidation propagation delays.

Inspect **bodies, headers, cache states, origin traces, data correctness, and privacy**—never HTTP status alone.

## 29. Case Exercise: `no-cache` Mistaken for "Do Not Store"

**Context:** An enterprise API has three endpoints:

1. **`GET /v1/catalog`**: public catalog changing every 30 minutes.
2. **`GET /v1/accounts/me`**: personal account with balance and contact address.
3. **`GET /v1/orders`**: authenticated tenant order list.

The team sets:

~~~http
Cache-Control: no-cache
~~~

on all three, thinking `no-cache` "turns off caching." Three symptoms appear:

- Catalog triggers heavy conditional GET traffic; CDN fails to cut origin requests as expected.
- An audit discovers browsers still retain account responses in HTTP cache.
- A CDN rule "cache all GETs 5 minutes" puts tenant A's orders at risk of wrong reuse when cache keys omit authorization context.

### 29.1. Root Cause Analysis

| Symptom | Cause | Proper Rule |
| --- | --- | --- |
| High catalog revalidation | `no-cache` mandates validation before reuse | Use explicit freshness like `public, max-age` and `s-maxage` |
| Account still stored in private cache | `no-cache` does not ban storage | When storage is disallowed: **`no-store`** |
| Cross-tenant order leak risk | Wrong shared caching/partitioning/CDN override | **`private`/`no-store`**; never shared-cache without guarantees |
| Team thought `304` = empty data | Misunderstood conditional response | `304` has no body; cache reuses stored representation after validation |
| Changed origin header yet CDN serves old body | Old entry still fresh | Purge/invalidate/version URLs |

### 29.2. Redesigning Policies by Risk

**Public catalog:**

~~~http
Cache-Control: public, max-age=120, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Encoding
~~~

Trade-off: 2-minute browser freshness, 5-minute shared cache freshness. If updates genuinely occur every 30 minutes with reliable invalidation, TTLs could go higher; these are design values, not mandatory standards.

**Sensitive account data:**

~~~http
Cache-Control: no-store
Content-Type: application/json
~~~

Bar HTTP cache storage while guarding TLS, auth, secrets, logs, app state, and exports.

**Tenant-scoped orders:**

~~~http
Cache-Control: private, no-cache
ETag: "orders-tenant-a-page-v7"
~~~

Use this **only if private caches are permitted to store order list bodies** and origin ensures proper validators and cache partitioning. If policy bans device storage of order lists, switch to **`no-store`**. Avoid embedding sensitive tenant strings in ETags if policy forbids disclosure; this ETag string is purely illustrative.

### 29.3. Handling Already-Cached Copies

Changing origin headers **does not recall previously stored copies**. A remediation plan includes:

1. Disable bad force-cache rules at CDN/gateway.
2. Purge affected cache keys/paths.
3. Deploy the new policy at origin and edge, verifying across POPs/regions.
4. Test two authorized tenants on identical URIs/headers.
5. Assess any exposed data and execute incident response/auditing per org policy.
6. Update logging, monitoring, and regression tests to prevent recurrence.

Never declare **"done"** just by observing `no-store` on a fresh response—verify existing cached copies and live infrastructure.

### 29.4. Self-Assessment Questions

1. Does **`no-cache`** forbid storing a response?
2. Does **`no-store`** erase existing screenshots or logs?
3. How does **`private`** differ from **`no-store`**?
4. When a **`no-cache`** response with an ETag hasn't changed, what status can origin return?
5. Does a `304` response carry a new body?
6. Is **`max-age=0`** equal to `no-store`?
7. Which cache tier does **`s-maxage=300`** target?
8. Does a request **`Cache-Control: no-cache`** change origin's response policy to `no-store`?
9. Why aren't `Authorization` or `Cookie` alone enough to skip CDN testing?
10. If a cache key drops **`Vary: Accept-Language`**, what goes wrong?
11. Why must tenant A's shared cache entry never be served to tenant B?
12. When origin deploys `no-store`, do old cached responses vanish immediately?
13. What duration does **`Age`** measure—is it local storage TTL?
14. When is **`immutable`** appropriate?
15. If a user loses permissions while the browser holds a fresh `private` response, what risk remains?
16. May **`stale-if-error`** keep serving balances after access is revoked?
17. Why does `curl` sending `If-None-Match` and getting `304` not display a cached body?
18. Why doesn't a high hit ratio prove caching policy is correct?

**Hints:** (1) No. (2) No. (3) `private` allows private caches; `no-store` forbids HTTP cache storage. (4) `304`. (5) No. (6) No. (7) Shared caches. (8) No. (9) Shared-cache rules/configs may still reuse under certain conditions. (10) Mixed languages. (11) Crosses authorization boundaries. (12) No, needs purge/invalidation. (13) HTTP response age. (14) Truly immutable content-hashed URLs. (15) Fresh private copies may be reused without contacting origin. (16) Never bypass permissions. (17) `curl` has no persistent cache. (18) Might be wrongly caching sensitive data.

## 30. Cache Design and Review Checklist Before Release

1. **Data:** Public, per-tenant, per-user, or contains secrets/PII?
2. **Store permission:** May HTTP caches—including private ones—hold bodies?
3. **No-cache:** Understood accurately as "may store, yet must revalidate"?
4. **No-store:** Needed to block caches from storing current responses?
5. **Private/public:** Is shared caching allowed and risk-assessed?
6. **Auth:** Do `Authorization`/`Cookie` affect permissions on this response?
7. **Shared cache rules:** Can CDN/gateway force-cache/override against policy?
8. **Cache key:** Are target URI, queries, `Accept`, language, encoding, and caller partitioning accurate?
9. **Vary:** Reflects every request header changing representations?
10. **TTL:** Are `max-age`, `s-maxage`, `Expires`, and heuristic caching explicitly controlled?
11. **Age:** Do caches compute current age and freshness properly?
12. **Validation:** Are `ETag`/`Last-Modified`/`If-None-Match`/`304` aligned with selected representations?
13. **No-cache request:** Do caches validate before reuse even when stored entries are fresh?
14. **No-store request:** Request/response unstored, without mistaking it for a purge?
15. **304:** Do caches merge metadata properly and hold a valid stored body?
16. **Stale:** Are `stale-while-revalidate`/`stale-if-error` bounded and security-checked?
17. **Outage:** May origin failures serve stale, or must they fail per correctness rules?
18. **Mutation:** Do `PUT`/`PATCH`/`DELETE` invalidate affected collections/pages/searches?
19. **Versioning:** How do schema/representation changes interact with older cached responses?
20. **Privacy:** Is `no-store` paired with TLS, log redaction, secret hygiene, and retention?
21. **Authorization:** Caching never crosses tenant/user/resource boundaries?
22. **CDN purge:** Switching `public` to `private`/`no-store` includes purging stale copies?
23. **Mobile/app caches:** Service Worker/SDK/Redis policies kept in sync?
24. **Performance:** Hit ratio, byte hit, 304 rate, origin RPS, egress, and latency measured?
25. **SLO:** Published staleness bounds meet business needs?
26. **Testing:** Tested multi-layer caches, two tenants, mutations, outages, and TTL edges?
27. **Observability:** Distinguishes browser HIT, CDN HIT, origin HIT/MISS, and stale served?
28. **OpenAPI:** Headers/`304`/conditional requests and policies documented?
29. **Rollout:** Policy changes have purge/rollback plans and post-deploy verification?
30. **Security review:** Tested cache poisoning, deception, key normalization, and sensitive logs?

## 31. Key Takeaways

- **`no-cache` and `no-store` are not synonyms.** `no-cache` allows storing eligible responses while mandating successful revalidation before reuse; `no-store` forbids HTTP caches from storing the response.
- **Response `Cache-Control` and request `Cache-Control` govern different directions.** Client `no-cache` does not force origin `no-store`; request `no-store` does not purge older entries.
- **`private` is not `no-store`.** `private` bars shared caches while allowing browser storage; `public` enables shared caching and must never be attached casually to user/tenant data.
- **`max-age`/`s-maxage` govern freshness**, not authorization to hold secrets. **`max-age=0` is not `no-store`**.
- **`ETag` + `If-None-Match` + `304`** enable revalidation and cut payloads; `304` carries no new body and never replaces authorization.
- **`Vary` and cache keys must be accurate** so languages, codings, queries, and callers never mix.
- **`no-store` does not erase logs, screenshots, app state, or older cached entries.** Protect sensitive data with purges on policy shifts, TLS, auth, logging hygiene, and retention.
- **Stale caching trades correctness for availability.** Use `stale-while-revalidate`/`stale-if-error` only when allowed and never across permission boundaries.
- **Mutations require invalidation** across lists/collections and multiple tiers; updating origin headers does not immediately clear CDN/browser entries.
- **Measure performance and test all layers:** high hit ratios mean nothing if responses return wrong or leaked data.
- `Cache-Control` is **part of the API contract** shared across users, SDKs, proxies, CDNs, and backends—pick directives around real data and client behavior.

**Normative References:** [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861), [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), and [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

Good caching design starts not with **"how do we turn caching off?"** but with **"what data may be stored, who may hold it, how long may it be reused, when must it be revalidated, and what happens when data or permissions change?"** Understanding **`no-cache`**, **`no-store`**, and related directives accurately lets an API maintain security while leveraging HTTP caching to cut latency and save resources.
