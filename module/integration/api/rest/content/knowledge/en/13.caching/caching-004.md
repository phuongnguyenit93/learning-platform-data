# Distinguishing no-cache and no-store

## 1. Both Contain "no", Yet Their Semantics Differ Completely

In a REST API, servers commonly return the **Cache-Control** header to instruct browsers, proxies, CDNs, and other HTTP caches on **whether a response may be stored** and **when a stored response may be reused**. Two of the most frequently misunderstood directives are:

- **no-cache:** a cache **may store** the response, but **must not use the stored response to satisfy a subsequent request without successful revalidation with the origin server**.
- **no-store:** a cache **must not store any part of the response or the request that generated it**, according to HTTP caching rules.

Therefore, **no-cache is not synonymous with "do not cache"**. In many applications, combining no-cache with **ETag** saves bandwidth while still verifying whether the resource has changed. Meanwhile, no-store is better suited when you want to avoid storing sensitive data in HTTP caches.

Consider two endpoints:

~~~http
GET /products/SKU-42 HTTP/1.1
Host: api.example.com
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-cache
ETag: "product-42-v7"

{"id":"SKU-42","name":"Bàn phím","priceMinor":799000}
~~~

The product can be stored in the cache. On the next use, however, the cache must ask the origin whether the version is still valid; if it is, the origin can return **304 Not Modified** and the cache uses the stored body.

For account data:

~~~http
GET /me/profile HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"displayName":"Người dùng A","email":"a@example.com"}
~~~

Here the API does not want a standards-compliant HTTP cache to store a copy of the response. **private** further emphasizes that the data is not meant for shared caches, while **no-store** is the directive that prevents storage—even in the client's private cache.

This lesson belongs to the **Caching** chapter of the **INTEGRATION_API_REST** module, where learners design REST APIs around resources, URIs, HTTP methods and status codes, and clear data contracts. Understanding no-cache/no-store properly also helps integrate pagination, ETags, OpenAPI, authentication, authorization, idempotency, error handling, and API testing with Java/Spring.

After this lesson, you will be able to explain both directives per RFC 9111, distinguish request and response directives, describe the revalidation flow with ETag and 304, select safe policies per resource, write Spring code, and design tests including CDN/proxy paths.

## 2. HTTP Cache Model: Storing Differs from Reusing

An HTTP cache can sit in multiple locations:

| Layer | Examples | Key Points |
| --- | --- | --- |
| **Private cache** | Browser HTTP cache or client cache dedicated to one user. | Can store personal data if the response permits; **private** does not forbid this cache type. |
| **Shared cache** | CDN, reverse proxy cache, forward proxy shared across users. | Requires accurate sharing policies to avoid serving user A's data to user B. |
| **Origin server** | Java/Spring API or service behind a gateway. | Provides resources, validators, and cache policies. |
| **Application cache** | Redis in a service, ORM cache, frontend state variables. | Not necessarily an HTTP cache; not automatically controlled by Cache-Control. |

Storing a response and reusing a response are **two separate decisions**:

1. **Store:** may the response be retained in the cache?
2. **Reuse:** on a subsequent request, may the cache use the held response to answer it? It must check freshness, validators, request directives, method, status, URL, Vary, and security policies.

~~~mermaid
flowchart TD
    A[GET to server / cache] --> B{Matching response in HTTP cache?}
    B -->|No| C[Call origin]
    B -->|Yes| D{Allowed to use immediately?}
    D -->|Yes, fresh and not restricted| E[Return stored copy]
    D -->|Must revalidate| F[Send conditional request to origin]
    F --> G{Origin returns 304?}
    G -->|Yes| H[Update metadata and use stored body]
    G -->|No, returns new 200| I[Use new response and apply cache policy]
    C --> I
~~~

In the **no-cache** flow, the "use immediately" branch **is forbidden** for the stored response without successful revalidation, even if the cache still considers the copy fresh. In the **no-store** flow, compliant caches **do not store the response so it cannot enter the reuse branch later**.

Key terms:

- **Freshness:** the period during which a response is considered fresh per cache rules, such as **max-age=120**.
- **Stale:** a response past its freshness lifetime or prevented from being used as fresh by other conditions.
- **Validation/revalidation:** asking the origin whether a stored copy is still valid, typically using **ETag/If-None-Match** or **Last-Modified/If-Modified-Since**.
- **Validator:** information emitted by the origin so clients/caches can check whether a representation has changed.

Never use "stored" and "served from cache without calling origin" interchangeably.

## 3. RFC 9111 Definitions and Direct Comparison Table

**RFC 9111 – HTTP Caching** defines the semantics of common Cache-Control directives alongside HTTP semantics in RFC 9110.

| Question | **Cache-Control: no-cache** | **Cache-Control: no-store** |
| --- | --- | --- |
| May the response be **stored** in an HTTP cache? | **Yes**, if other storage conditions allow. | **No**, compliant caches must not store it. |
| May the stored copy be reused **without asking the origin**? | **No**; successful validation is required before reuse. | No copy is stored under this directive to reuse. |
| Can **ETag → 304** save sending the response body? | **Yes**, this is a classic use case. | Do not rely on storing the body in HTTP cache after a no-store response. |
| Suitable for frequently changing, non-sensitive data? | Usually **yes**, if revalidation cost is acceptable. | Usable, though forfeits HTTP cache body reuse benefits. |
| Suitable for **avoiding storing sensitive data**? | **Insufficient**, since storage is still permitted. | **More suitable** for instructing caches not to store. |
| Must the server always return a new body? | **No**; it can return 304 with no body. | In a normal reload flow, no HTTP-cached copy is eligible for reuse; a new successful response with content typically carries the representation. |
| Does it automatically delete previously existing copies? | **No**. | **No guarantee of retroactively deleting** copies stored before the policy changed. |
| Does it block logs, screenshots, user-saved downloads, frontend state, or DB caches? | **No**. | **No**; its main effect applies to compliant HTTP caches. |

**Mnemonic:** **no-cache = storable, must ask before reuse**; **no-store = do not store**.

### 3.1. "Must Not Reuse" Is a Real Validation Requirement

With **Cache-Control: no-cache** on a response, a cache must not decide on its own to use the old body merely because:

- some **max-age** indicates it is fresh;
- the customer called the same URL seconds ago;
- the cache already holds the full body to render;
- the system wants to save one network trip.

The cache requires a successful validation step with the origin before using the stored copy to answer a subsequent request. Without a suitable validator, it can still contact the origin and receive **200** with a fresh body; lack of a validator never grants permission to reuse the old copy.

### 3.2. Scope and Limitations of no-store

**no-store** defines an obligation for standards-compliant HTTP caches. It is **not** an end-to-end data erasure mechanism, does not guarantee browsers hold no UI state, does not delete files users save, and does not stop applications from logging or downstream systems from persisting data outside the HTTP caching model.

Even when no-store is honored, APIs must still enforce access control, encrypt transport, avoid sending unnecessary secrets, restrict logging, and enforce application-layer data retention policies. It reduces cache retention risk rather than replacing comprehensive security design.

## 4. Distinguish Response Directives from Request Directives

Cache-Control appears in both **HTTP responses** and **HTTP requests**, yet the party issuing the directive and the practical effect differ.

### 4.1. Directives from the Server Response

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "v7"
Content-Type: application/json

{"id":"p-42","priceMinor":799000}
~~~

The server allows caches to keep the response, but wants them to revalidate before using it next time.

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accessToken":"<sensitive-value>"}
~~~

The server instructs caches **not to store** any part of the associated request/response per response `no-store` semantics. The example intentionally illustrates highly sensitive data; in production systems, minimize returning tokens in payloads or logs and apply appropriate protections.

### 4.2. Directives from the Client Request

A client can proactively request revalidation:

~~~http
GET /products/p-42 HTTP/1.1
Cache-Control: no-cache
~~~

**Request no-cache** asks caches not to use a stored response to fulfill this request without successful origin validation. It is a "please re-check" signal, not a command to wipe the entire cache.

A client can also send:

~~~http
GET /reports/financial-summary HTTP/1.1
Cache-Control: no-store
~~~

**Request no-store** instructs caches not to store any part of this request or its response. It **does not mean** the server declared `no-store` responses for all clients, nor does it delete pre-existing cache entries. For resource policies to apply consistently across clients, **the server should emit proper Cache-Control response headers**.

### 4.3. Responsibility Matrix

| Source | Header | Interpretation |
| --- | --- | --- |
| Origin returning response | **Cache-Control: no-cache** | Response may be stored, but reuse requires validation. |
| Origin returning response | **Cache-Control: no-store** | Caches must not store the corresponding request/response. |
| Client sending request | **Cache-Control: no-cache** | For this request, caches must revalidate stored copies before use. |
| Client sending request | **Cache-Control: no-store** | Caches must not store this exchange's request and response. |

**Never use request headers as a sole security measure.** Other clients or crawlers may omit them, whereas the server knows the resource's sensitivity.

### 4.4. What Does the Browser Reload Button Indicate?

Browsers may send specialized request directives when users click Reload or Hard Reload; exact behavior depends on the browser, service workers, and cache state. Never conclude "clicking Reload means the response was no-store" or "DevTools Disable cache means the server emits no-store".

When evaluating an API policy, **read the exact response Cache-Control in network traces**, inspect subsequent requests, and verify behavior through a real cache.

## 5. The no-cache Flow with ETag and 304 Not Modified

This classic example shows why **no-cache still involves cache storage**.

### 5.1. First Call: Fetch and Store Representation

~~~http
GET /products/p-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-cache
ETag: "product-p42-v7"

{"id":"p-42","name":"Bàn phím","priceMinor":799000}
~~~

An eligible HTTP cache can keep both the JSON body and the ETag **"product-p42-v7"**.

### 5.2. Second Call: Mandatory Revalidation Before Reusing Old Body

When the client requests the same representation again, the cache issues a **conditional GET** to the origin:

~~~http
GET /products/p-42 HTTP/1.1
If-None-Match: "product-p42-v7"
~~~

If the current representation still matches:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-p42-v7"
Cache-Control: no-cache
~~~

**304 has no response body.** The cache updates relevant metadata per HTTP rules and uses the stored representation to complete the client request. A cache may return a 200 body to the client after receiving 304 from the origin; what the client sees depends on cache and API layers, but the 304 itself is a validation signal rather than a new JSON payload.

If the product price changed, the origin can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-cache
ETag: "product-p42-v8"

{"id":"p-42","name":"Bàn phím","priceMinor":749000}
~~~

The cache can update its stored copy per policy and use the new body.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP Cache
    participant O as Origin API
    C->>K: GET /products/p-42
    K->>O: Initial GET
    O-->>K: 200 + body + ETag + no-cache
    K-->>C: 200 + body
    Note over K: May store body/ETag
    C->>K: Second GET
    K->>O: GET + If-None-Match: "v7"
    O-->>K: 304 Not Modified
    Note over K: Validation succeeded; use stored copy
    K-->>C: Representation from cache
~~~

**Trade-off:** requests still require an origin round-trip, so **no-cache does not eliminate round-trip latency or server validation load**. It reduces network payload transfer when unchanged, especially for large JSON/files. If the origin lacks validators or cheap validation, bandwidth savings shrink noticeably.

### 5.3. How Does This Sequence Change with no-store?

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"p-42","priceMinor":799000}
~~~

Compliant caches do not store this response's body, so on the next GET they cannot reconstruct content from that stored copy after a 304 response. Even if the server emits an ETag, **ETag does not permit storing the response despite no-store**.

Avoid saying "no-store completely forbids 304": if a client or component sends a conditional request with a valid validator, the origin can still return 304 per HTTP conditional semantics. What `no-store` dictates is **not storing the response in HTTP caches**, not barring clients from ever using conditional headers. Without a matching valid body, a standalone 304 cannot render the representation.

## 6. Validators: ETag, Last-Modified, and Conditional Checks

### 6.1. ETag and If-None-Match

**ETag** is an origin-issued label identifying a representation. Caches or clients send **If-None-Match** to ask the origin whether the representation has changed:

~~~http
GET /products/p-42 HTTP/1.1
If-None-Match: "product-p42-v7"
~~~

If unchanged, GET can receive **304**; if changed, it receives the new body (typically **200**). A good ETag must change whenever relevant content of the representation changes. If an API returns user-specific prices while the ETag depends solely on `productId` or a shared version, it can cause wrong matches and data leaks when one cache handles multiple representations.

### 6.2. Last-Modified and If-Modified-Since

Another option:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT
Content-Type: application/json

{"id":"p-42","priceMinor":799000}
~~~

Next time, the cache sends:

~~~http
GET /products/p-42 HTTP/1.1
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
~~~

Last-Modified typically has one-second precision in HTTP-date format, so be cautious when resources can update multiple times within a second. ETag fits better when exact version tracking is needed. When a request includes both **If-None-Match** and **If-Modified-Since**, HTTP precondition precedence rules must be applied; avoid writing two independent ad-hoc branches that conflict.

### 6.3. Strong vs. Weak ETags and Concurrency Control

~~~http
ETag: "p42-v7"
ETag: W/"p42-v7"
~~~

The two lines are **two separate examples**, not a single response sending two ETag values. The **W/** prefix denotes a weak validator, suitable when representations are semantically equivalent without necessarily being byte-for-byte identical.

For conditional **GET/If-None-Match**, HTTP applies weak ETag comparison per the corresponding semantics. For conditional updates via **If-Match** to prevent lost updates, strong comparison is what matters; never apply GET revalidation rules mechanically to **PUT/PATCH**.

**Caching** and **optimistic concurrency control** both use ETags but serve different goals:

- GET + If-None-Match → checks whether an old representation can be reused; may return 304.
- PATCH + If-Match → updates only if version matches; may return **412 Precondition Failed** on mismatch.

### 6.4. Cache Variants and Vary

Suppose the same URL can return Vietnamese or English content:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
Vary: Accept-Language
ETag: "product-p42-vi-v7"
Content-Language: vi
~~~

**Vary** helps caches distinguish representations by the listed request headers. If the server localizes content without declaring an appropriate Vary, a cache might serve Vietnamese when the client requested English. Similar issues happen with Content-Encoding or other representation choices.

**Vary does not replace authorization.** Do not assume **Vary: Authorization** suffices for authorization and shared caching of tenant data. If a response contains personal information, choose proper cache policies and check permissions at the origin rather than relying on a variant header alone.

## 7. Distinguishing from private, public, max-age, and must-revalidate

To understand no-cache/no-store thoroughly, compare them side by side with other Cache-Control directives:

| Directive | Core Meaning | Do Not Confuse With |
| --- | --- | --- |
| **no-cache** | May store, but requires successful validation before every reuse. | **no-store** |
| **no-store** | Must not store request/response per cache rules. | **no-cache** |
| **private** | Forbids shared caches from storing response; private caches may store. | Blocking all caches from storing. |
| **public** | Permits storage in shared caches under applicable conditions. | Guaranteeing it is safe to expose any data. |
| **max-age=120** | Freshness lifetime of at most 120 seconds, accounting for response age and other rules. | Forcing cache use for 120 seconds or always bypassing origin. |
| **s-maxage=300** | Freshness policy for shared caches, taking effect per standard semantics. | Rules for private browser caches. |
| **max-age=0** | Freshness lifetime of 0; usually leads to revalidation upon reuse. | Completely equivalent to **no-cache** in all scenarios. |
| **must-revalidate** | When stale, must not reuse without successful validation per rules. | Forcing validation even while the response is still fresh. |
| **immutable** | Hints that the response does not change within its stated freshness lifetime. | Safe use on URLs with arbitrarily changing content. |

### 7.1. Why Is private Insufficient to Protect Secrets?

~~~http
Cache-Control: private
~~~

This header stops **shared caches** from storing the response, yet still allows **private caches** to store it if other conditions pass. That can work for a low-sensitivity personal dashboard, but fails the goal "do not let caches hold account data".

To forbid storage:

~~~http
Cache-Control: private, no-store
~~~

**no-store** already forbids HTTP cache storage; **private** may be added to clarify intent and help readers recognize the response is user-scoped. Never treat **private** as a substitute for no-store.

### 7.2. Why Is max-age=0 Not Fully Equivalent to no-cache?

~~~http
Cache-Control: max-age=0
~~~

This header sets the freshness lifetime to 0 under the corresponding semantics. In many normal reload flows, it leads the cache to check the origin before continuing. However, **no-cache** explicitly states **do not reuse the stored response without successful validation**, even if some other rule might treat the response as fresh.

Do not substitute `max-age=0` for `no-cache` just because they "look similar" when business policy mandates **revalidation before every reuse**.

### 7.3. must-revalidate Takes Effect Only When Stale

~~~http
Cache-Control: max-age=60, must-revalidate
~~~

The response may be used while fresh within the eligible period. Once stale, the cache must not arbitrarily reuse it without validation, even in many situations where the origin is unreachable. **must-revalidate does not force the cache to check the origin on every GET while fresh**, so it is also distinct from no-cache.

### 7.4. public and s-maxage Do Not Make Secret Data Safe

A public endpoint with no user data and stable content can use:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Never copy that configuration onto **GET /me/profile**, personal order lists, or token-bearing responses. Evaluate data nature, Authorization, cookies, Vary, and URL shareability before permitting shared cache storage.

## 8. Choosing Policies by REST API Resource

Avoid a blanket "cache everything" annotation across an entire controller. A single API can contain data types with vastly different lifetimes and sensitivities:

| Resource / Situation | Goal | Suggested Headers | Explanation |
| --- | --- | --- | --- |
| **GET /products/{id}**, frequently changing price/stock, public data | Check version before reuse while saving body transfer. | **Cache-Control: no-cache** + **ETag** | Storable, 304 when unchanged. |
| **GET /me/profile**, contains personal info | Prevent storing response in HTTP caches. | **Cache-Control: private, no-store** | Do not rely solely on private/no-cache. |
| **GET /orders/{id}** per tenant, has recipient address | Prevent caches from keeping sensitive info. | **Cache-Control: no-store** | Always authenticate/authorize and avoid caching personal data. |
| **GET /dashboard/preferences** storable privately, low sensitivity | Let browser cache hold copy but always verify version. | **Cache-Control: private, no-cache** + **ETag** | Shared caches skip; private caches may store and revalidate. |
| **GET /assets/app.abc123.js**, content hash in URL | Maximize performance when content is unchanged. | **Cache-Control: public, max-age=31536000, immutable** | Safe only when URL changes with content. |
| **GET /catalog/categories**, public, rarely changes | Allow short-term caching. | **Cache-Control: public, max-age=120** | Reduces origin round-trips; accepts brief staleness per contract. |
| **GET /reports/payroll.csv** permission-gated, sensitive | Do not store body in HTTP caches. | **Cache-Control: private, no-store** | Does not stop users from explicitly saving downloaded files. |
| **POST /auth/token**, response carries token | Prevent storing secrets in HTTP caches. | **Cache-Control: no-store** | Does not prevent logging or insecure client token storage. |
| **404** for a resource that may appear soon | Avoid keeping not-found errors long. | Explicit cache policy, e.g., **no-cache** or **no-store** per sensitivity. | Some error responses are HTTP-cacheable; must account for them. |

**These are reference options, not a mandatory table for every system.** Data, SLOs, security requirements, browser/CDN behavior, and origin capacity determine final choices.

### 8.1. Frequently Changing Data That Must Stay Fast: Balancing Two Goals

Setting **no-cache** on every product saves body bytes when unchanged yet still requires contacting the origin for validation. If millions of clients poll a public endpoint rapidly, revalidation requests still create load. When a product tolerates 30–120 seconds of update delay, **max-age** or a dedicated CDN policy may fit better.

Conversely, if prices can change at checkout time, seeing a revalidated representation **never replaces** price verification during order placement. Pricing rules must be validated on the server with authoritative data and transactions.

### 8.2. Sensitive Data Is Not Only Access Tokens

Order details, medical histories, payslips, account numbers, shipping addresses, or identifying fields may require `no-store` depending on policy. A response carrying personal data is not automatically safe simply because:

- the API requires a bearer token;
- the URL uses hard-to-guess UUIDs;
- the body is encrypted in transit via HTTPS;
- **Vary: Authorization** is present;
- **Cache-Control: private** is attached.

Each addresses a different risk; **no-store specifically controls storage at the HTTP cache layer**.

## 9. Authorization, Cookies, CDNs, and Leak Scenarios

### 9.1. Beware of Responses to Requests Carrying Authorization

HTTP defines rules restricting shared caches from using responses to requests containing an **Authorization** header, unless permitting directives or conditions apply. Still, never use that as an excuse to skip setting **Cache-Control** on responses with sensitive data.

For example:

~~~http
GET /orders/ord-123 HTTP/1.1
Authorization: Bearer <access-token>
~~~

If the server accidentally emits:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=3600
Content-Type: application/json

{"id":"ord-123","recipientAddress":"..."}
~~~

that is a serious red flag: **public** can alter the conditions permitting shared caches to store the response, while the body carries personal data. Design by what data is shareable, not merely by whether Authorization is present.

### 9.2. Set-Cookie Is Not a No-Cache Directive

A response with **Set-Cookie** must not be assumed automatically equivalent to **no-store** in every situation. If content is session-dependent or personal, apply proper Cache-Control policies, secure cookie attributes, and test across real caches.

Likewise, **Vary: Cookie** can distinguish variants, yet is not a security boundary sufficient to replace access checks and `no-store` for protected data.

### 9.3. Both Gateway and CDN Must Be Tested

~~~mermaid
flowchart LR
    B[Browser private cache] --> C[CDN shared cache]
    C --> G[API Gateway]
    G --> O[Spring Origin API]
    O -.->|Cache-Control, ETag, Vary| C
    C -.->|Cache policy and response| B
~~~

A CDN configuration can ignore origin headers, apply URL-based cache rules, strip headers, or cache 404 errors for its own duration. A controller returning the right headers in unit tests **does not prove** external internet requests receive the intended policy or behave properly.

Test across layers:

1. Call the origin directly in a controlled environment and inspect headers.
2. Call through the gateway/CDN and verify headers reaching the client are not altered unexpectedly.
3. Send two requests for the same URL; observe Cache-Status or infrastructure diagnostic headers if available.
4. Test with **two different users/tenants** and verify no representation is shared improperly.
5. Test after modifying content, rotating tokens, or revoking permissions.

Headers such as **Age**, **Cache-Status**, **Via**, or CDN-specific headers assist diagnostics, though you must understand exact provider semantics; never infer "no Age header means the response was definitely not cached".

## 10. no-store Is Not an Invalidation Mechanism

**Cache invalidation** ensures stale stored copies are no longer served erroneously when a resource changes. **no-store** is not a "clear all caches" command, and **no-cache** is not a "purge cache" command.

For example, a product was previously served with:

~~~http
Cache-Control: public, max-age=3600
~~~

Later the team updates the policy to:

~~~http
Cache-Control: no-store
~~~

Caches **may still hold older copies** from before the policy change; changing origin headers does not force every cache holding a fresh old copy to contact the origin immediately to learn the new policy. You may need CDN purge/invalidation, versioned URIs, or waiting for older copies to expire per their issued policy.

### 10.1. Resource Updates and Invalidation

Upon a successful **PUT/PATCH/DELETE**, caches apply URI invalidation semantics for unsafe methods; however, scope and timing should not be viewed as instant synchronization across every tier. If the system uses Redis application caches, search indexes, or custom-configured CDNs, dedicated invalidation is also needed.

A product API can:

- attach an **ETag** derived from representation version;
- bump the version when price, description, or returned fields change;
- let **GET no-cache** revalidate via conditional requests;
- actively purge TTL-cached CDN entries when early visibility is needed;
- avoid using **no-store** as a band-aid for application-layer versioning/invalidation bugs.

### 10.2. no-store Does Not Replace Idempotency

A POST creating an order or payment may be retried due to network loss, gateway timeout, or client retry. Attaching:

~~~http
Cache-Control: no-store
~~~

to the POST response **does nothing** to ensure the operation executes only once. You need an **Idempotency-Key**, business constraints, or proper deduplication. Caching governs **storing and reusing HTTP representations**; idempotency governs **the side effects of command processing**.

## 11. Implementation with Java/Spring

Examples below use modern Spring MVC/Spring Boot. **ProductService**, **ProfileService**, and DTOs are hypothetical components; the goal is illustrating Cache-Control emission and conditional GET handling. Production systems must add security, transactions, error mapping, and gateway testing.

### 11.1. no-cache with ETag for Public Products

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

record ProductView(
        String id,
        String name,
        long priceMinor,
        long version
) {}

interface ProductService {
    ProductView getPublishedProduct(String id);
}

@RestController
@RequestMapping("/products")
class ProductController {
    private final ProductService service;

    ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<ProductView> get(
            @PathVariable String id, WebRequest webRequest) {

        ProductView product = service.getPublishedProduct(id);

        // Version must change whenever the public representation changes.
        String etag = "\"product-" + product.id()
                + "-v" + product.version() + "\"";

        // Spring evaluates HTTP preconditions rather than manual ETag string matching.
        if (webRequest.checkNotModified(etag)) {
            return ResponseEntity
                    .status(HttpStatus.NOT_MODIFIED)
                    .cacheControl(CacheControl.noCache())
                    .eTag(etag)
                    .build();
        }

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noCache())
                .eTag(etag)
                .body(product);
    }
}
~~~

Key details:

- **CacheControl.noCache()** emits the `no-cache` policy; **it does not forbid storage**.
- **WebRequest.checkNotModified(etag)** handles conditional GET via framework logic, avoiding naive ETag comparisons that fail on tag lists or weak validators.
- The **304 Not Modified** response carries no body; the 200 body is sent only when needed.
- **Version** must fully represent the representation. If prices differ by tenant, language, or identity, account for representation variants and matching cache policies. Never reuse a shared ETag that leaks another user's data.
- If an endpoint requires Authorization and contains personal data, **do not copy the product no-cache example** without assessing body-storage risk.

### 11.2. no-store for Personal Profiles

~~~java
import java.security.Principal;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record ProfileView(String displayName, String email) {}

interface ProfileService {
    ProfileView findForAuthenticatedUser(String userId);
}

@RestController
@RequestMapping("/me")
class ProfileController {
    private final ProfileService service;

    ProfileController(ProfileService service) {
        this.service = service;
    }

    @GetMapping("/profile")
    ResponseEntity<ProfileView> profile(Principal principal) {
        // Security filters must ensure only an authenticated principal
        // can reach this endpoint.
        ProfileView value = service.findForAuthenticatedUser(
                principal.getName());
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(value);
    }
}
~~~

**CacheControl.noStore()** instructs caches not to store the response. If the system wants privacy made explicit as well, `private, no-store` can be configured per API policy and builder support. Never read **principal** from client-supplied query parameters; rely on authenticated identity and enforce permissions in the service.

### 11.3. API Errors Also Need a Cache Policy

For instance, authentication or authorization failures can return **401/403** with Problem Details per **RFC 9457**. When responses carry sensitive details or account context, apply an appropriate **no-store** policy:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Authentication required","status":401}
~~~

Not every error requires the same policy. A **404** for a public resource may be cached briefly; a **404** signaling permission boundaries or personal resources needs stricter handling. Choosing 401/403/404 is an authentication and authorization decision—never alter it arbitrarily just to make caching easier.

### 11.4. Set Headers at the Right Layer

In Spring, headers can be emitted from **ResponseEntity**, filters, or cache/security configurations. If multiple layers write Cache-Control, they risk overwriting each other or producing conflicting directives:

~~~http
Cache-Control: public, max-age=3600
Cache-Control: no-store
~~~

Do not design assuming clients will "pick the right one". Establish one unified policy per endpoint and test final responses **after the gateway**. Incompatible directives create complex, unpredictable behavior or cause caches to skip storage; avoid emitting conflicting combinations from the outset.

## 12. Documenting Cache Policy in OpenAPI 3.1

OpenAPI does not activate caching; it documents headers and possible responses.

~~~yaml
openapi: 3.1.0
info:
  title: Catalog and Profile API
  version: 1.0.0
paths:
  /products/{id}:
    get:
      summary: Get public product information
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
        - in: header
          name: If-None-Match
          required: false
          description: Validator used to check stored representation
          schema:
            type: string
      responses:
        '200':
          description: Current representation
          headers:
            Cache-Control:
              description: no-cache; storable but must revalidate
              schema:
                type: string
              example: no-cache
            ETag:
              description: Representation validator
              schema:
                type: string
              example: '"product-p42-v7"'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '304':
          description: Representation unchanged per conditional GET
          headers:
            Cache-Control:
              schema: {type: string}
              example: no-cache
            ETag:
              schema: {type: string}
          # 304 has no response content.
        '404':
          description: Product not found
  /me/profile:
    get:
      summary: Get authenticated user's profile
      responses:
        '200':
          description: Personal profile, not stored in HTTP caches
          headers:
            Cache-Control:
              schema: {type: string}
              example: no-store
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Profile'
        '401':
          description: Valid authentication missing
components:
  schemas:
    Product:
      type: object
      properties:
        id: {type: string}
        name: {type: string}
        priceMinor: {type: integer, format: int64}
    Profile:
      type: object
      properties:
        displayName: {type: string}
        email: {type: string}
~~~

This is an illustrative excerpt; a production API also requires **securitySchemes**, complete body schemas, structured error responses, and access control requirements. OpenAPI describes intent, while **actual HTTP responses govern cache behavior**.

## 13. Testing Cache-Control and Revalidation

### 13.1. Functional Test Matrix

| ID | Scenario | Expectations to Verify |
| --- | --- | --- |
| C01 | First GET on product | **200**, **Cache-Control: no-cache**, valid ETag and JSON. |
| C02 | GET same product with matching If-None-Match | **304**, no response body. |
| C03 | Update price then GET with old ETag | **200** with new body and different ETag. |
| C04 | Authenticated GET profile | **200**, **Cache-Control: no-store**, not shared-cached. |
| C05 | GET profile with different identity | Never receives previous user's profile, despite same URI. |
| C06 | Missing or invalid token | **401**, valid WWW-Authenticate, safe body/cache policy. |
| C07 | Product has vi/en variants | Vary/validators accurate per representation if language-negotiated. |
| C08 | Cache receives no-cache response, called again while fresh | Still revalidates with origin before reuse. |
| C09 | Cache receives no-store response | Does not store response per HTTP cache rules. |
| C10 | Previously max-age=3600, now changed to no-store | Plan exists to invalidate/purge old entries; do not assume they vanish automatically. |
| C11 | With CDN or gateway | Response headers to client and cache behavior match published config. |
| C12 | 404 for public resource that may appear later | Does not keep returning stale 404 beyond business-allowed window. |
| C13 | Request sent with Cache-Control: no-cache | Cache must validate before reusing stored response. |
| C14 | Request sent with Cache-Control: no-store | Cache must not store that exchange's request/response. |
| C15 | HEAD/304 | No body returned, metadata and semantics preserved properly. |

Specifically, **C08–C09 cannot be proven by controller unit tests alone**. A real HTTP cache or standards-compliant test proxy is needed between client and origin to measure whether responses were stored and whether origin revalidation calls occurred.

### 13.2. curl Examples

~~~bash
# Read status and response headers actually returned by origin/gateway.
curl -i 'https://api.example.com/products/p-42'

# Test conditional GET with received ETag.
curl -i \
  -H 'If-None-Match: "product-p42-v7"' \
  'https://api.example.com/products/p-42'

# Force cache revalidation for the current request.
curl -i \
  -H 'Cache-Control: no-cache' \
  'https://api.example.com/products/p-42'

# Inspect response of personal endpoint (illustrative token only).
curl -i \
  -H 'Authorization: Bearer <access-token>' \
  'https://api.example.com/me/profile'
~~~

Note: plain **curl** commands from a terminal do not prove whether a browser or CDN stores responses. They verify status/headers and allow manually sending conditional requests. To verify caching behavior, place a real HTTP cache in the path and observe origin requests or cache metrics/logs.

### 13.3. Spring MockMvc Examples

Assuming ProductService returns product **p-42** at version 7 and ProfileController requires proper authentication:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.springframework.http.HttpHeaders;

mockMvc.perform(get("/products/p-42"))
    .andExpect(status().isOk())
    .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL, "no-cache"))
    .andExpect(header().string(
            HttpHeaders.ETAG, "\"product-p-42-v7\""));

mockMvc.perform(get("/products/p-42")
        .header(HttpHeaders.IF_NONE_MATCH, "\"product-p-42-v7\""))
    .andExpect(status().isNotModified())
    .andExpect(content().string(""));

// Must attach a valid principal/token per the test security setup.
mockMvc.perform(get("/me/profile"))
    .andExpect(status().isOk())
    .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL, "no-store"));
~~~

The final test **passes only** when the test request is authenticated or security provides a test principal. If the API requires a token and credentials are omitted, expect 401 rather than 200. Never disable security in security integration tests just to check headers; test both the 401 flow and different users' data.

### 13.4. Testing Cache Behavior Across Two Layers

An integration scenario should:

1. Route the client through the cache to the origin and issue the first **GET /products/p-42**. Origin returns 200, no-cache, ETag v7.
2. Issue a second call. Inspect origin logs: the cache must send revalidation (e.g., If-None-Match v7), not serve the old body while skipping the origin.
3. Origin returns 304. Verify the client receives the proper representation with no duplicated body or corrupted metadata.
4. Bump version to v8. The next call must show new content, never using v7 without successful validation.
5. Repeat with **GET /me/profile** emitting `no-store`; verify the cache does not store or serve user A's copy to user B.
6. Test while the origin is temporarily unreachable. Stored `no-cache` responses must not be replayed as if revalidation succeeded.
7. If a CDN is present, check CDN rules as well, since they may block or override origin Cache-Control.

To evaluate reliability, combine **trace IDs**, origin request logs, cache hit/revalidation metrics, and per-URI/tenant tests. Relying on a single header line is insufficient to prove infrastructure compliance.

## 14. Performance Trade-offs and Illustrative Numbers

Suppose a product endpoint returns an average **40 KB** JSON body, handles **1,000 GETs per second**, and over an observation window **80%** of checks detect no change.

- If every request re-downloads the full body, payload traffic alone is roughly **40 MB/second** by simple arithmetic excluding headers/protocol overhead.
- With **no-cache + ETag** returning 304 for unchanged checks, JSON payload sent from the origin drops significantly; at 80% unchanged, body traffic falls to roughly **8 MB/second** for genuinely changed responses, before counting HTTP/304 bytes and real variance.
- Yet **the origin still processes revalidations for those requests**; `no-cache` does not turn the problem into "zero requests reach the server".
- Choosing a **max-age** allowing fresh reuse without revalidation sends fewer requests to the origin, at the cost of clients seeing un-updated content within the accepted window.
- Using **no-store** prevents HTTP caches from storing bodies to serve future requests; this may increase transfer volume while better meeting storage-avoidance goals.

This is a **hypothetical model**, not a benchmark or SLA. Measure against real payloads, mutation rates, header sizes, compression, CDN tiers, latency, connection reuse, origin cost, and security policies. Never optimize bandwidth by letting shared caches store sensitive data.

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Why Is It Wrong or Dangerous? | Fix |
| --- | --- | --- |
| "no-cache means store nothing." | Caches can still store the body. | Use **no-store** when the real goal is forbidding storage. |
| "no-store just means always revalidate." | no-store forbids storage, unlike ETag/304 from a held copy. | Pick no-cache if storage and revalidation are desired. |
| Using **private** instead of **no-store** for tokens/sensitive profiles | Private caches are still permitted to store. | Use **no-store** per data protection needs. |
| Treating **max-age=0** as identical to no-cache | Semantics differ; no-cache forbids reuse without validation even when fresh. | Declare no-cache if that strict condition is needed. |
| Thinking **must-revalidate** always hits the origin | Fresh responses can still be used during freshness lifetime. | Decide whether revalidation is needed on every reuse. |
| Thinking **ETag** enables caching despite no-store | Validators do not override storage prohibitions. | Align validators and cache policies. |
| Testing only the controller, ignoring the CDN | Infrastructure may override/strip headers or cache by wrong policy. | Integration tests across the full delivery path. |
| Using **public** on tenant-scoped responses | Shared caches may retain private data. | Classify data and configure no-store/private properly. |
| Assuming **Set-Cookie** prevents caching by default | Not a cache directive replacing no-store. | Declare Cache-Control explicitly and test behavior. |
| Switching policy to no-store and assuming all old caches are wiped | no-store does not retroactively invalidate previously fresh entries. | Purge/invalidate/version URIs when needed. |
| Returning the same ETag for user-specific representations | Validation may cause clients to receive wrong copies. | Scope ETags to representations/variants with proper Vary/cache scope. |
| Using no-store to solve duplicate POST retries | Cache policy does not enforce business idempotency. | Idempotency keys/transactions/deduplication. |
| Logging PII because the response is no-store | Cache policy does not govern logging pipelines. | Redact data, restrict access, and manage retention. |
| Ignoring 404/401/403 in cache policies | Errors can also be stored/reused under HTTP rules. | Document and test policies on relevant error responses. |

## 16. Practical Exercise: Choosing Policies for an E-Commerce API

### 16.1. Scenario

An e-commerce platform has these endpoints:

1. **GET /catalog/products/{id}** returns public name and description; price may change during the day.
2. **GET /me/account** returns the user's name, email, phone number, and address.
3. **GET /orders/{id}** returns an order with shipping address and payment status.
4. **GET /assets/app.4f19b2.js** is a JavaScript file named by content hash.
5. **POST /payments** creates a payment transaction, risking client retries when a gateway returns 504.

One team member proposes attaching **Cache-Control: no-cache** to **every** endpoint because "we don't want stale cached data". Another proposes **no-store** on everything to "ensure it's always fresh". The system runs Spring Boot behind a CDN with a browser frontend.

### 16.2. Requirements

1. Select a cache policy for each endpoint and explain trade-offs across freshness, bandwidth, and security.
2. Describe two consecutive product GET requests with ETag: first 200, second unchanged.
3. Show why `no-cache` **is insufficient** for profile responses containing sensitive data.
4. Explain why `no-store` **does not replace** duplicate-payment prevention mechanisms.
5. Propose a test proving the CDN does not leak orders between tenant A and tenant B.
6. If products previously had **max-age=3600**, does switching to `no-store` immediately wipe all old caches?

### 16.3. Reference Solution

| Endpoint | Suggested Policy | Reason |
| --- | --- | --- |
| GET product | **no-cache** + **ETag** if revalidation before reuse is needed; consider short **max-age** if update lag is acceptable. | Public data, saves re-downloading bodies. |
| GET profile | **private, no-store** | Avoid HTTP caches storing personal data. |
| GET personal order | **no-store** | Sensitive data and permissions; do not rely solely on UUIDs. |
| GET fingerprinted asset | **public, max-age=31536000, immutable** | Hash URL changes when content changes; saves requests. |
| POST payment | **no-store** for responses with sensitive info; **Idempotency-Key** for requests and transaction controls. | no-store does not prevent duplicate backend processing. |

For GET product, the origin initially returns **200 + body + Cache-Control: no-cache + ETag: "v7"**. Once a cache holds v7, subsequent GETs must validate with **If-None-Match: "v7"**. If unchanged, the origin returns **304** with no body and the cache uses the stored representation per the rules.

For the profile, **no-cache** still permits eligible caches to store the body, thus failing the goal of avoiding personal data retention. **no-store** does not stop app state or logs from storing data, yet explicitly forbids HTTP cache storage.

For POST payment, even if the client gets 504, the command may already have committed. Retry design must rely on idempotency keys, transaction status, or controlled deduplication, not Cache-Control.

To test the CDN, use **two identities/tenants**, call the same templated route, verify every request goes through permission checks with no cross-user bodies/headers, and inspect CDN cache status/rules. When switching policy from **max-age=3600** to **no-store**, plan **purge/invalidation** for old entries; the new header does not ensure previously stored caches clear immediately.

### 16.4. Advanced Questions

- If the server returns **Cache-Control: no-cache, max-age=600**, can a cache serve the stored body for 600 seconds without validation?
- If a **no-store** response also includes an ETag, can the client expect the browser to save the body to benefit from 304s?
- If frontend JavaScript keeps profile info in state after GET, does `no-store` automatically clear that state when the user logs out?
- If GET product has **Vary: Accept-Language**, is a single shared ETag across two languages always accurate?

**Hints:** (1) no, `no-cache` requires validation before reuse; (2) no, `no-store` forbids HTTP caches from retaining that body; (3) no, application state must be cleared explicitly; (4) representation-accurate ETags and identifiers per variant are needed, never share them arbitrarily.

## 17. Checklist for Designing and Evaluating HTTP Caching

- [ ] Clearly separate **storing a response** from **reusing a stored response**.
- [ ] Understand **no-cache** allows storage but **requires successful revalidation** before reuse.
- [ ] Understand **no-store** instructs HTTP caches **not to store** the corresponding request/response.
- [ ] Distinguish client **request Cache-Control** from server **response headers**.
- [ ] Do not treat `no-store` as a retroactive eraser for old caches, logs, or frontend state.
- [ ] Choose cache policies based on each resource's **sensitivity and freshness requirements**.
- [ ] Responses with tokens or PII have appropriate `no-store`; do not rely solely on `private`/HTTPS/UUIDs.
- [ ] With `no-cache`, include validators like ETag/Last-Modified when helpful, plus bodyless 304 handling.
- [ ] ETags accurately reflect representation version, accounting for Vary and translations.
- [ ] 304 has no JSON body; clients/caches know how to use stored copies after validation.
- [ ] Do not confuse **private**, **max-age=0**, or **must-revalidate** with `no-cache`/`no-store`.
- [ ] Be cautious with Authorization, Set-Cookie, shared caches, and error responses.
- [ ] Test every policy behind the **gateway/CDN**, not just at the controller.
- [ ] Test across distinct users/tenants to prevent cross-user cache leaks.
- [ ] Maintain a purge/invalidation plan when changing policies or updating key resources.
- [ ] Never use caching to solve idempotency or business optimistic locking.
- [ ] Spring controllers/filters emit consistent headers; OpenAPI documents relevant policies.
- [ ] Test status codes, Cache-Control, ETag, If-None-Match, 304, 401/403, and real cache behavior.
- [ ] Measure revalidation round-trips, 304 ratios, saved bytes, and origin load.

**Conclusion:** **no-cache** and **no-store** are not two ways of writing the same policy. **no-cache permits storage yet forces caches to revalidate before reuse**, enabling ETag and 304 savings for frequently changing resources. **no-store prevents HTTP caches from storing responses**, fitting scenarios where sensitive data retention must be minimized. Making a REST API both fast and safe requires combining Cache-Control with validators, Vary, Authorization, access control, CDN policies, OpenAPI, and end-to-end testing—never inferring system-wide safety from a directive name or a single response header alone.
