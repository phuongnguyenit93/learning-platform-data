# Codes 301, 302, 303, 307, and 308 and Their Impact on Methods During Redirection

## 1. HTTP redirection is part of the integration contract

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**. The contract does not merely specify requests, responses, URIs, data, and error codes; it must also tell the caller what to do when a resource or result needs to be accessed at another URI.

Codes **301, 302, 303, 307, and 308** all belong to the **3xx (Redirection)** class, yet they do not issue the same instruction. The most critical distinction in API design is: **after receiving a redirect response, which HTTP method does the client send on the next request?**

Suppose a client sends:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"orderId":"ORD-81","amountMinor":250000}
~~~

If the server returns a 3xx code with a `Location` header, the client may send another request to the indicated URI. However, the new request might be **GET** or remain **POST**, depending on the status code and client policy. This difference directly impacts **body retransmission, authentication, side-effecting operations, timeouts, retries, and compatibility**.

### Three questions to ask

1. **Is the URI move temporary or permanent?** Should the client keep using the old URI on future calls?
2. **Preserve the method or switch to retrieving a result?** POST carries data, unlike GET which merely reads a resource.
3. **Can and should the client follow redirects automatically?** This also depends on the library, permissions, origin, sensitive data, and ability to replay the request body.

**Principle:** A 3xx code does not execute the next request by itself. It provides information so the client or user agent can decide how to proceed. HTTP libraries may follow redirects automatically, be configured not to follow them, or stop upon encountering unsafe conditions.

## 2. Reading the request–response sequence during a redirect

A redirection exchange involves at least **two HTTP round trips** if the client chooses to follow the redirect:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Initial API endpoint
    participant B as Target URI
    C->>A: Request 1: METHOD /old-path
    A-->>C: Response 3xx + Location: /new-path
    Note over C: Determine method, body, permissions, and redirect policy
    C->>B: Request 2: METHOD? /new-path
    B-->>C: Final response
~~~

Example with a read-only resource:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 301 Moved Permanently
Location: /v2/catalog
~~~

The client can continue with:

~~~http
GET /v2/catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"sku":"BOOK-42","priceMinor":125000}]}
~~~

With **GET**, this sequence is straightforward because there is no request body to resend, and GET carries **safe** semantics. With **POST, PUT, PATCH, or DELETE**, changing the method or re-sending the body must be considered much more carefully.

### Location is redirect metadata

`Location` indicates the **URI-reference of the suggested target**. It can be:

- An absolute URI: `Location: https://api.example.com/v2/catalog`.
- A relative reference: `Location: /v2/catalog`.

The client must resolve relative references against the current request URI. A redirect response lacking a valid target may lack sufficient information to automatically perform the subsequent request.

**Do not confuse 3xx redirects with 304:** `304 Not Modified` relates to reusing a cached copy for a conditional request, not an instruction to change URI and method like the codes analyzed here.

## 3. The most important comparison table

| Code | Standard name | Permanence | When initial request is **POST** | When initial request is **PUT/PATCH/DELETE** | Use case |
| --- | --- | --- | --- | --- | --- |
| **301** | Moved Permanently | **Permanent** | User agent **may** change POST to GET when auto-following | In principle, do not change method for this redirect | Resource URI moved permanently, especially GET |
| **302** | Found | **Temporary** | User agent **may** change POST to GET for historical compatibility | In principle, do not change method for this redirect | GET target temporarily moved; do not want clients to switch permanently |
| **303** | See Other | Directs retrieval of **another URI**; not a permanent move notice | Retrieve target via **GET** (or HEAD if appropriate) | Retrieve target via **GET/HEAD**, rather than repeating original action | POST/Redirect/GET; retrieving results post-processing |
| **307** | Temporary Redirect | **Temporary** | **Must preserve POST** if auto-following; body must be replayed suitably | **Must preserve method** | Temporary processing relocation without altering the operation |
| **308** | Permanent Redirect | **Permanent** | **Must preserve POST** if auto-following; body must be replayed suitably | **Must preserve method** | Permanent endpoint move while keeping request semantics |

**Core differences:**

- **301/302** carry a historical exception allowing **POST → GET** on auto-redirect; the client is **not required** to always convert POST.
- **303** actively directs the client to perform **a retrieval request** at another URI, typically GET.
- **307/308** are designed so the **request method must not be changed** when automatically redirecting.
- **301/308** express a **permanent** URI move; **302/307** express a **temporary** move.

Note that if the client does not follow redirects automatically, **there is no second request**, so method-preservation/conversion rules apply when the client actually executes the redirect.

## 4. 301 Moved Permanently: permanent move, POST may become GET

**301 Moved Permanently** indicates that the target resource has been assigned a new permanent URI. The server typically provides `Location`, and appropriate links/callers can update to use the new URI in the future.

### 4.1. Example suitable for GET

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 301 Moved Permanently
Location: /v2/products/BOOK-42
~~~

The client can then send:

~~~http
GET /v2/products/BOOK-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-42","available":15}
~~~

If this is indeed the new canonical URL and the contract remains compatible, 301 helps clients on the old URI migrate gradually.

### 4.2. Pitfall when 301 is returned for POST

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"customerId":"CUS-81","sku":"BOOK-42"}

HTTP/1.1 301 Moved Permanently
Location: /v2/orders
~~~

Under current HTTP semantics, a user agent **is permitted** to convert a **POST** to a **GET** during automatic 301 redirection for compatibility with historical implementations. When doing so, the client also **stops sending the previous POST request body**.

A client might issue the follow-up request:

~~~http
GET /v2/orders HTTP/1.1
Host: api.example.com
~~~

This is **completely different** from the intent “create an order”. Another client might preserve POST depending on policy, causing inconsistent behavior across consumers.

**Do not rely on 301 to guarantee a POST keeps its method and body.** If you truly need to preserve the request on a permanent endpoint move, **308** expresses that unambiguously.

### 4.3. 301 can leave long-term effects

Because 301 denotes a permanent move, clients, browsers, and caches may remember or update how they access the URI under appropriate conditions. When testing URI migrations, choose cache policies, transition windows, and rollback options carefully; do not emit a permanent 301 just to route around brief maintenance.

## 5. 302 Found: target temporarily moved, POST also has historical exceptions

**302 Found** indicates the resource temporarily resides at a different URI. The client can access the indicated URI for the current request, while future requests should still target the **original URI** unless updated otherwise.

Example where a read endpoint is temporarily served from another cluster:

~~~http
GET /v1/public-catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 302 Found
Location: https://read.example.com/public-catalog
~~~

The client can continue with GET to the new address. This usage requires no body preservation and does not alter business operations.

### 5.1. Where does 302 with POST create ambiguity?

~~~http
POST /v1/report-exports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"period":"2026-11"}

HTTP/1.1 302 Found
Location: /v1/export-gateway
~~~

When auto-following **302**, a user agent **may convert POST to GET**. Thus the client may send:

~~~http
GET /v1/export-gateway HTTP/1.1
Host: api.example.com
~~~

If `/v1/export-gateway` expects a POST with a JSON body, this request is **not equivalent** to the original. If the intent is to temporarily relocate POST execution, **307 Temporary Redirect** explicitly mandates preserving the method.

### 5.2. 302 is not a catch-all code for every redirect

Historically, many applications used 302 after processing a form POST to send the browser to a result page. Modern semantics provide **303 See Other** to clearly express **POST completed → GET another resource**; 302 should not be used in place of 303 when method conversion is a design requirement.

## 6. 303 See Other: after an operation, retrieve another resource

**303 See Other** directs the client to **another URI** to perform a retrieval request, typically **GET**. It is useful when the previous operation's response is provided indirectly via another resource. When a client follows 303 after POST, the intent is **not to re-submit the POST operation at the new URI**.

### 6.1. POST/Redirect/GET pattern

Example website submitting an order confirmation form:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

cartId=CART-81&confirm=true

HTTP/1.1 303 See Other
Location: /orders/ORD-42/confirmation
~~~

The client follows the redirect with a retrieval request:

~~~http
GET /orders/ORD-42/confirmation HTTP/1.1
Host: shop.example.com

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html><body>Order ORD-42 has been recorded.</body></html>
~~~

Because the result is retrieved via **GET**, refreshing the confirmation page does not directly re-submit the order-creation POST. This is the classic goal of **POST/Redirect/GET (PRG)**.

**However, PRG does not automatically prevent duplicate execution of the original POST** if the network drops the response and the client explicitly resends it. Order creation/payment still needs idempotency or outcome verification when significant side effects exist.

### 6.2. 303 after POST/PUT/PATCH/DELETE

303 can be used after **a non-GET method** to point to where the result can be read:

~~~http
POST /v1/price-calculations HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"shipmentId":"SHIP-18"}

HTTP/1.1 303 See Other
Location: /v1/price-calculations/CALC-91/result
~~~

The client then **GETs** the result URI per contract.

For a **HEAD** request, the client may use HEAD to fetch metadata at the other URI; for other methods, switching to GET is standard behavior. 303 is not meant to copy the body or repeat the state-changing operation at `Location`.

### 6.3. Distinguishing 303 from 201 and 202

Three scenarios may look similar, yet carry different commitments:

| Actual outcome | Reasonable status | Meaning to the client |
| --- | --- | --- |
| POST created a new resource; want to confirm where it exists | **201 Created** with `Location` | Resource created; URI can be used to access it |
| POST accepted work to run later; final outcome not yet ready | **202 Accepted** with tracking info | Must check progress and final outcome |
| POST processed; server wants client to **read another resource** to view result | **303 See Other** with `Location` | Perform GET/HEAD at the new URI |

**`Location` on 201 and `Location` on 303 serve different semantics.** On 201, it typically identifies the newly created resource. On 303, it points to another resource used to retrieve an indirect response. Do not replace all resource-creation responses with 303 if API consumers need creation details directly in the first response.

### 6.4. Benefits and limitations for integration APIs

303 is helpful when the result resides at a stable retrieval URI or when cleanly separating a write operation from reading the result. However, not every HTTP SDK auto-follows 303 redirects, and clients that do not auto-follow must handle `Location` themselves. Document the **exchange sequence**, final response schema, and required permissions.

## 7. 307 Temporary Redirect: preserve method during temporary redirect

**307 Temporary Redirect** indicates a temporary target **without automatically changing the method**. When the client follows the redirect, the new request must use the same method as the original request.

### 7.1. Temporary POST endpoint redirect example

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-CUS81-20261127

{"customerId":"CUS-81","sku":"BOOK-42"}

HTTP/1.1 307 Temporary Redirect
Location: https://orders-backup.example.com/v1/orders
~~~

If the client is permitted to follow the redirect and can replay the body, it sends:

~~~http
POST /v1/orders HTTP/1.1
Host: orders-backup.example.com
Content-Type: application/json
Idempotency-Key: order-CUS81-20261127

{"customerId":"CUS-81","sku":"BOOK-42"}
~~~

**POST remains POST**; the request body is not converted into a GET. Because the redirect points to a different host here, **forwarding policies for Authorization, cookies, tokens, and sensitive data must be checked first**. Security-conscious clients may disable auto-redirecting.

### 7.2. Also applies to PUT, PATCH, and DELETE

Example:

~~~http
PUT /v1/preferences/CUS-81 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"emailNotifications":true}

HTTP/1.1 307 Temporary Redirect
Location: /v1/settings/CUS-81
~~~

The client follows 307 with **PUT /v1/settings/CUS-81**, without converting it to GET. These semantics also apply to PATCH and DELETE. Nevertheless, the client must verify whether the new target **accepts the same operation and data contract**.

### 7.3. 307 does not mean follow redirects at any cost

If the body comes from a one-shot non-seekable stream, the library may be **unable to replay the body**. In that case, the client should abort and report an error or require a replayable body mechanism, rather than silently sending an incomplete request.

307 also does not guarantee the original request **had zero side effects** before the server returned the redirect. The contract must ensure redirecting endpoints forward only at safe boundaries; for side-effecting operations, design idempotency to handle lost responses or retries.

## 8. 308 Permanent Redirect: permanent move while preserving method

**308 Permanent Redirect** describes a permanent URI move while **prohibiting the user agent from changing the request method** when following the redirect. This is the key difference from 301 for POST.

Example permanently moving a profile update endpoint:

~~~http
PATCH /v1/accounts/ACC-42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "account-v3"

{"displayName":"Nguyen An"}

HTTP/1.1 308 Permanent Redirect
Location: /v2/accounts/ACC-42
~~~

Client follows the redirect:

~~~http
PATCH /v2/accounts/ACC-42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "account-v3"

{"displayName":"Nguyen An"}
~~~

The client must not change PATCH to GET due to 308. Note carefully: **preserving method and body does not guarantee the v1 contract is compatible with v2**. If v2 changed the schema, ETag rules, permissions, or PATCH semantics, a bare redirect can fail or apply an unintended update.

### 8.1. Temporary or permanent?

| Need | Suitable code when method must be preserved |
| --- | --- |
| Redirecting a write endpoint to another upstream during maintenance | **307 Temporary Redirect** |
| Official URI change where new API supports identical method/body | **308 Permanent Redirect** |

308 may cause clients or caches to keep using the new URI on future calls per their policies. If the migration is not yet stable or frequent rollbacks may be needed, do not casually emit a **permanent** redirect code.

### 8.2. Do not blindly use 308 as an API versioning mechanism

Suppose `/v1/payments` accepts `amountMinor`, while `/v2/payments` changed its schema to a `money` object. Returning 308 makes the client replay the **exact v1 body** to v2; that performs no schema translation. You need a compatibility layer, adapter, or genuine client upgrade plan.

**Method-preserving redirects solve URI routing**, not **data contract or business semantics migration**.

## 9. Five codes on the same POST request: different outcomes

Suppose a client wants to send:

~~~http
POST /old/commands HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"command":"reserve","sku":"BOOK-42","quantity":2}
~~~

Each response below issues a different directive:

| Initial response | Method client may/must use when following | Original request body | Design expectation |
| --- | --- | --- | --- |
| **301** + `Location: /new/commands` | POST **may** become GET | If changed to GET, POST body is not replayed as before | Permanent move, but **uncertain** POST preservation |
| **302** + `Location: /temporary/commands` | POST **may** become GET | If changed to GET, POST body is not replayed as before | Temporary routing, but **uncertain** POST preservation |
| **303** + `Location: /results/R-91` | **GET** (or HEAD as appropriate) | Body is not replayed as a POST | Read a result resource |
| **307** + `Location: /temporary/commands` | **POST** | Preserves content when replayable | Temporarily relocate POST execution |
| **308** + `Location: /new/commands` | **POST** | Preserves content when replayable | Permanently relocate POST execution |

If the initial request is **GET**, keeping GET in most cases makes these codes look similar. Differences become obvious when the initial request **mutates state** or carries a **body**.

### Quick selection flowchart

~~~mermaid
flowchart TD
    A["Need to return a redirect for request?"] --> B{"Goal is to read another resource<br/>after the operation?"}
    B -- "Yes" --> C["303 See Other"]
    B -- "No" --> D{"Must preserve method<br/>when client follows redirect?"}
    D -- "Yes" --> E{"Permanent URI change?"}
    E -- "Yes" --> F["308 Permanent Redirect"]
    E -- "No" --> G["307 Temporary Redirect"]
    D -- "No, mostly GET" --> H{"Permanent URI change?"}
    H -- "Yes" --> I["301 Moved Permanently"]
    H -- "No" --> J["302 Found"]
~~~

This is a **practical decision tree**. Before picking a code, also weigh permissions, body replayability, target endpoint compatibility, caching, and client auto-redirect capabilities.

## 10. Browsers, SDKs, proxies, and API gateways may behave differently

Returning the right status from the server is not enough to guarantee every integrating client behaves as expected.

### 10.1. Automatic redirect following

HTTP clients typically offer configurations such as:

- **Do not follow redirects**: receive the 3xx response and read `Location` manually.
- **Follow redirects automatically**: issue the next request up to a hop limit.
- **Conditional auto-follow**: only for GET/HEAD, only same-origin, or stop on unsafe method/body combinations.

An SDK may return only the **final response** after following multiple redirects. Checking only the final response can hide that POST turned into GET at an intermediate step.

### 10.2. Request body replayability

For **307/308**, preserving the method usually requires **resending the same request content**. Libraries can do this for buffered JSON bodies, yet fail on file streams or single-read data sources.

Questions to ask before enabling auto-follow:

1. Can the request body be re-read from the start?
2. Does the client enforce size limits on buffered bodies?
3. Did the server already execute the initial request before redirecting?
4. If the response on the second leg is lost, does the operation carry an idempotency key?
5. Does the configuration forward authentication credentials to the new host?

Never silently drop the body and send an incomplete request, nor switch to GET to “work around” a non-replayable stream when the status mandates preserving the method.

### 10.3. Proxies/gateways can intercept or alter behavior

An API gateway might resolve redirects internally, pass 3xx back to the client, or forward requests per configuration. Identify **which component actually follows the redirect**, because that determines who controls method, body, credentials, and timeouts.

For example, a frontend using HTTP/2 while the gateway calls the backend over HTTP/1.1 does not alter **301/302/303/307/308 semantics**. Still, proxy settings, body buffering, and cross-origin Location handling can change observable behavior.

## 11. Security during redirects: is the new host actually trustworthy?

A redirect can send a request to another URI—even another host. That is directly a security decision.

### 11.1. Open redirects

If a server lets an arbitrary parameter dictate `Location` without validation:

~~~text
GET /redirect?next=https://attacker.example/collect
~~~

the server becomes an **open redirect**, steering users or clients to unintended websites. Authentication flows, callbacks, or links from emails can be abused via open redirects.

Design guidance:

- Validate targets against an appropriate host/scheme/path **allowlist**.
- Prefer internal relative URIs when navigating only within the same service.
- Never trust a client-supplied `next` or `returnUrl` unchecked.
- Never embed tokens or secrets in redirect URIs.

### 11.2. Forwarding Authorization and cookies

Suppose a client calls:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.com
Authorization: Bearer <secret-token>
Content-Type: application/json

{"orderId":"ORD-81","amountMinor":250000}

HTTP/1.1 307 Temporary Redirect
Location: https://external.example/payments
~~~

If the client automatically replays **POST** to another host, the payment body may be sent to the new target. Never assume the new host shares the same trust level or is authorized to receive the same token.

Clients should verify:

- **Scheme:** never downgrade from HTTPS to HTTP for sensitive data.
- **Origin/host:** is it on the allowed list for this operation?
- **Credentials:** should Authorization or cookies be resent? Usually restricted by origin and security policy.
- **Body:** does it contain sensitive data or side-effecting operations?
- **Permissions:** does the new target share the same auth contract and data scope?

Libraries may strip auth headers on cross-origin redirects—a helpful safeguard, yet the system **must test the actual client in use** rather than relying on assumptions.

### 11.3. Never use redirects to bypass authorization checks

If the old endpoint checks permissions while the target endpoint skips them, a redirect creates a vulnerability. **Every directly callable endpoint** must enforce authentication and authorization properly. 301/302/307/308 do not replace validation, access control, rate limiting, or auditing at the destination.

## 12. How do redirects relate to idempotency and network errors?

A redirect is not a “retry” of the same HTTP exchange, yet it causes the client to **issue an additional request**. For side-effecting methods, execution boundaries must be clear.

### 12.1. What if the server already did work before returning a redirect?

Suppose the initial endpoint created the order and then returned **307** to another endpoint. The client auto-follows 307 and resends the order-creation POST. If both endpoints execute order creation, the system could create **two orders**.

Therefore, when using **307/308** to route request execution, ensure the gateway/old endpoint **performs no business side effects before redirecting**, or enforce strong cross-endpoint deduplication.

### 12.2. Idempotency keys for creation or payment operations

Example sending the same intent:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: payment-ORD-81-01

{"orderId":"ORD-81","amountMinor":250000}
~~~

When following 307/308, retaining the idempotency key (when permitted and within security scope) lets the target endpoint recognize the same intent. However, **the header alone does not prevent duplicates**: both sides must design key storage, payload matching, key scoping, and operation outcome replay.

If the first request committed yet the 3xx or final response was lost, the client may not know the state. In that case, **query by request ID**, check **operation status**, or reconcile before issuing a new creation request.

### 12.3. Deadlines must cover the entire redirect chain

Example:

~~~text
Client time budget: 3 seconds

Request to old URI:         0.4 seconds
Receive & process redirect: 0.1 seconds
Request to new URI:         1.8 seconds
Total:                      2.3 seconds
~~~

These numbers are hypothetical. A client can slow down due to fresh DNS/TLS handshakes, cross-region routing, or multiple hops. An **overall deadline** should govern the entire chain of related requests rather than granting fresh unlimited time per hop.

Bound the maximum redirect count and detect **loops** like `/a → /b → /a` to prevent infinite waiting or load.

## 13. Redirects, caching, and URI migration plans

301 and 308 signal **permanent** moves; 302 and 307 signal **temporary** moves. This difference affects bookmarked/configured URIs, redirect caching, and operations planning.

### 13.1. Permanent moves do not update clients instantaneously

Some SDKs hardcode URIs in configuration or source code and never permanently switch just from receiving 301/308. When migrating an API endpoint:

1. Announce the new URI in documentation and SDKs.
2. Ensure the new endpoint is compatible with the promised method, headers, body, and auth.
3. Verify whether each consumer type follows redirects.
4. Monitor traffic still hitting the old endpoint.
5. Establish a deprecation window and rollback support.

### 13.2. Be careful with caching redirects

Redirect responses can be cached when HTTP caching rules and client/cache policies allow. In particular, **permanent** codes may be retained longer than expected; cache policies and browser behavior should be tested.

Never rely solely on “temporary” in a status name to conclude no layer will cache it. To explicitly control storage duration, declare an appropriate `Cache-Control` header and verify through real proxies/CDNs.

Example during a trial phase:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /temporary/orders
Cache-Control: no-store
~~~

Here, `no-store` forbids storing the response under standard HTTP caching rules, though it does not replace managing client or proxy route configs. Only emit permanent redirect codes once the migration is proven stable and the new endpoint is compatible.

### 13.3. Redirects do not manage API versioning by themselves

If `/v1/orders` and `/v2/orders` have **different schemas and semantics**, returning 308 will not transform v1 payloads. Providers need an adapter, compatibility endpoint, or consumer upgrade plan. Compatibility spans **status codes, methods, requests/responses, versions, permissions, and error behavior**—not just URIs.

## 14. Designing APIs to use redirects for the right purpose

### Case A — Read resource changes official URI

**Context:** `GET /v1/articles/A-7` moved its canonical URI to `/v2/articles/A-7`; both representations satisfy the read contract.

**Recommendation:** **301 Moved Permanently** with the new `Location`.

**Conditions:** verify the new GET returns equivalent data; read permissions and caching work; migration has been announced.

### Case B — Temporarily routing a write operation to another backend

**Context:** `POST /v1/imports` must be served by a temporary backend during maintenance, preserving the request body.

**Recommendation:** **307 Temporary Redirect**.

**Conditions:** clients support following 307 and replaying bodies; target is in a trusted zone; tokens and idempotency are handled properly; old endpoint creates no side effects before redirecting.

### Case C — Permanently moving a PUT endpoint

**Context:** `PUT /v1/preferences/CUS-81` moves to `/preferences/CUS-81` with an unchanged operation contract.

**Recommendation:** **308 Permanent Redirect**.

**Conditions:** target supports identical method, content type, schema, concurrency/ETag, and auth; consumers are ready for the new address.

### Case D — User submits a form and lands on a confirmation screen

**Context:** `POST /checkout` finishes processing; the website wants the browser to load the result page via GET.

**Recommendation:** **303 See Other**, `Location` pointing to the confirmation page.

**Conditions:** POST is protected against duplicate execution on lost responses; GET page is authorized; result URI is readable.

### Case E — GET URI temporarily served from another region

**Context:** during an operational event, a GET resource is served from a temporary endpoint.

**Recommendation:** **302 Found** for GET when write-method preservation isn't needed. If preserving methods uniformly across operations, consider **307**.

**Conditions:** client resolves Location, origin and permissions are valid; plan exists to return to the original URI.

## 15. Designing redirect tests

**Do not test only the 3xx response.** Verify the **subsequent request** that the browser, SDK, proxy, or gateway actually emits.

| Test scenario | Expectation to verify |
| --- | --- |
| GET receives 301 | Client follows with GET to new URI when configured; no redirect loop |
| POST receives 301 | Identify whether client converts to GET; do not assume POST preservation |
| POST receives 302 | Verify historical POST → GET behavior; never use as a method-preserving contract |
| POST receives 303 | Client sends **GET** to result URI without re-sending POST body |
| PUT/PATCH receives 303 | Client switches to retrieving result via GET/HEAD instead of repeating operation |
| POST receives 307 | Method stays POST; body replayed intact if client follows |
| DELETE/PUT receives 307 | Method unchanged; target backend supports corresponding operation |
| POST receives 308 | Method stays POST; permanent URI plan and body compatibility verified |
| Client with auto-follow disabled | Returns 3xx + Location for application to handle properly |
| Body is a single-read stream | Client refuses to replay if unable to replay safely |
| Location points to different origin | No Authorization/cookie/body leaked outside trusted boundary |
| Location downgrades HTTPS to HTTP | Client/security policy blocks downgrade if required |
| Repeated redirect hops | Hop limit, timeout, and loop detection enforced |
| Cached redirect response | Temporary URI not pinned too long; rollback takes effect |
| Write request times out mid-redirect chain | No duplicate transaction created on policy-compliant retry |
| New endpoint uses incompatible v2 schema | Never blindly replay v1 body; adapter or upgrade required |

### Pseudocode template for a redirect-aware client

~~~text
function requestWithRedirect(originalRequest):
    current = originalRequest
    visited = set()
    deadline = originalRequest.deadline

    for hop in 0..maxRedirects:
        if current.url in visited:
            return error("redirect loop")
        visited.add(current.url)

        response = send(current, remainingTime(deadline))
        if response.status not in [301, 302, 303, 307, 308]:
            return response

        target = resolveLocation(current.url, response.Location)
        if not isAllowedTarget(target, current):
            return error("unsafe redirect target")

        if response.status == 303:
            current = makeRetrievalRequest(target, current)
        else if response.status in [307, 308]:
            if not canReplayBody(current):
                return error("body cannot be replayed")
            current = moveRequestPreservingMethod(current, target)
        else:
            // 301, 302: apply client's POST -> GET policy.
            current = apply301or302Policy(current, target)

    return error("too many redirects")
~~~

This is **pseudocode to explain decisions**, not production-ready code. Real implementations must also handle method-specific headers, stripping body/content headers when switching to GET, credential safety, URI fragments, relative Locations, cancellation, and logging.

## 16. Scenario exercises

### Question 1 — Moving an order-creation endpoint

An API wants to move `POST /v1/orders` to `POST /v2/orders` while keeping the same JSON body. Between 301 and 308, which should be chosen? Why?

### Question 2 — Confirmation page after user checkout

A browser sends a POST to confirm a purchase. The server finishes processing and wants the browser to display `GET /orders/ORD-42/confirmation`. Choose 302, 303, or 307?

### Question 3 — Maintenance backend switch

Endpoint `PATCH /profiles/ACC-42` must temporarily shift to another cluster. Choose 302 or 307 to preserve the method?

### Question 4 — Sensitive data and cross-origin redirect

A client receives `307` to a different host while sending a payment POST carrying Authorization and a sensitive body. What must the client check before following?

### Question 5 — Schema-incompatible redirect

A v1 endpoint accepts `amountMinor` while v2 requires a `money` object. The server returns 308 from v1 to v2. What can go wrong even though POST is preserved?

### Question 6 — Intermediate responses hidden

A client auto-follows a 307 → 308 → 200 chain, yet application logs show only 200. How do you investigate which targets the request traversed, and what is the risk when retrying POST?

### Suggested answers

1. **308 Permanent Redirect**: expresses a permanent move while preserving method; verify body/schema compatibility and client support.
2. **303 See Other**: clearly expresses the retrieval GET after POST; still protect the original POST against duplicate execution.
3. **307 Temporary Redirect**: preserves PATCH while redirecting to a temporary target.
4. Check HTTPS scheme, trusted origin, credential policy, permissions on the new target, body sensitivity, and replay/idempotency support.
5. 308 does not transform v1 JSON into v2 JSON; the new endpoint may reject or misprocess it. Use an adapter/versioning rather than bare redirection.
6. Safely enable redirect-chain observability in the client/gateway, logging URIs and statuses without secrets; retrying POST after a timeout requires an intent identifier and outcome lookup to avoid duplicates.

## 17. API redirect design checklist

- [ ] Clearly determined whether the **URI change is temporary or permanent**.
- [ ] Clearly determined whether **the request method/body must be preserved**.
- [ ] Used **303** when transitioning from an operation to retrieving a result.
- [ ] Did not assume **301/302** always preserve POST; verified actual user-agent behavior.
- [ ] Used **307/308** when method preservation is required; client can safely replay the body.
- [ ] `Location` is valid, with relative URI resolution and allowed-target validation.
- [ ] Authorization, cookies, tokens, and sensitive bodies are never forwarded to untrusted origins.
- [ ] Target endpoint enforces authentication, authorization, validation, and rate limiting normally.
- [ ] Redirects do not silently alter schema/version semantics unexpectedly for consumers.
- [ ] Side-effecting POST/PATCH operations have idempotency or post-failure outcome lookup.
- [ ] Hop limits, overall deadlines, loop detection, and unsupported-redirect handling are in place.
- [ ] Caching and permanent URI policies are controlled with migration/rollback plans.
- [ ] Tested requests **after** redirection, including method, body, headers, permissions, and final response.
- [ ] OpenAPI docs and SDK guides specify 3xx statuses, Location, and required client behavior.

---

**Takeaway:** **301** and **302** allow **POST to convert to GET** when clients auto-follow redirects; **303** actively directs clients to a **GET/HEAD** retrieval to read a result; **307** and **308** require **preserving the method**, for **temporary** and **permanent** routing respectively. In API integration, picking the right code goes hand-in-hand with controlling **Location, request bodies, credentials, idempotency, timeouts, caching, and compatibility**, because an improper redirect can alter the business meaning of a request.