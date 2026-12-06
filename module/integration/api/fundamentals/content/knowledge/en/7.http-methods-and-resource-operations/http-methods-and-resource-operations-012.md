# Design Pitfalls When Using GET to Mutate Data or POST for Every Operation

An API can "work" when every endpoint accepts HTTP requests and returns JSON, yet still be a **dangerous or hard-to-integrate communication contract** if it misuses HTTP method semantics. The two most common mistakes are:

1. Using `GET` to **perform business mutations**, such as deleting orders, charging money, confirming deliveries, or sending emails.
2. Using `POST` for **every operation**, including looking up an object or listing data, preventing integrated systems from leveraging standard HTTP semantics.

The issue is not about whether a URL looks "pretty or ugly." The HTTP method is a signal telling clients, HTTP libraries, browsers, proxies, caches, monitoring systems, and intermediaries **whether a request may be treated as read-only, safely retried, needs deduplication, and can be cached**.

This lesson belongs to **HTTP Method Semantics and Resource Operations**. Its goal is to recognize flawed designs, explain consequences at the network and business layers, and choose methods matching resources and integration needs. Examples draw from sales, reservation, and order APIs, yet the principles apply broadly to internal systems and partner APIs alike.

## 1. HTTP Methods Are Part of the Contract, Not Just Syntax

Consider two requests with identical-looking URLs:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

~~~http
DELETE /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

Both point to the same order, yet **the interaction intent is completely different**: `GET` requests reading a representation; `DELETE` requests removing the resource's association at the target URI per contract. Whether `DELETE` is permitted on an order depends on lifecycle and business rules.

If replaced with:

~~~http
GET /v1/orders/ord_517?delete=true HTTP/1.1
~~~

the API has swapped semantics: external components are entitled to treat this as a **safe read operation**, while the server intends to delete data.

Similarly, if an API only publishes:

~~~text
POST /v1/api
body: {"action":"getOrder","orderId":"ord_517"}

POST /v1/api
body: {"action":"deleteOrder","orderId":"ord_517"}

POST /v1/api
body: {"action":"listOrders","status":"confirmed"}
~~~

then **method and URI no longer help clients recognize the task**. It can still be implemented as an intentional RPC endpoint, yet it must self-describe many properties that a resource-oriented API expresses out of the box via HTTP.

### Basic semantics table

| Method | Common Purpose | Safe? | Idempotent per HTTP Semantics? |
| --- | --- | --- | --- |
| `GET` | Read a resource or list | Yes | Yes |
| `HEAD` | Read metadata like GET without receiving a response body | Yes | Yes |
| `OPTIONS` | Query supported communication options | Yes | Yes |
| `POST` | Submit representation for target resource to process; often used to create | Not guaranteed | Not by default |
| `PUT` | Create/replace resource state at a defined URI | No | Yes |
| `PATCH` | Apply partial modifications per patch format | No | Not by default |
| `DELETE` | Request removing resource association at target URI | No | Yes |

`TRACE` is also classified by HTTP as safe/idempotent, yet is usually disabled for security reasons and is not a typical method for designing integration APIs.

**Safe** and **idempotent** are two distinct properties; never use them interchangeably. The next sections clarify the difference, as this lies at the root of both design mistakes.

## 2. Safe Does Not Mean the Server Writes Absolutely Nothing

A **safe** method indicates that the client **does not request and bears no responsibility for business state changes** as the intended effect of the request.

Example of a valid `GET`:

~~~http
GET /v1/products/sku_17 HTTP/1.1
Accept: application/json
~~~

The server may still perform internal work such as:

- Writing access logs, metrics, or traces.
- Updating operational counters.
- Warming or refreshing a cache entry.
- Automatically handling system maintenance work independent of client intent.

Those side effects are not business changes requested by the client. The key point is that **resending GET must not intentionally create orders, transfer funds, delete resources, grant permissions, or send commands affecting the outside world**.

### Bad example: GET deletes a resource

~~~http
GET /v1/orders/ord_517/delete HTTP/1.1
~~~

Even though the URL contains the verb `delete`, **the HTTP method is still GET**. To clients and intermediaries, this request carries safe read semantics. If the handler actually deletes the order, the design violates that commitment.

### Bad example: GET initiates a payment transaction

~~~http
GET /v1/payments/pay_88/capture HTTP/1.1
~~~

Capturing funds is a critical business effect. Never place it behind GET because a single visit or link scan can trigger unwanted consequences.

### Easily confused case: GET creates a statistics record

If when reading a product, the server increments `viewCount` for analytics, that can be an operational consequence of reading. Yet if `viewCount` directly changes **user quotas, payable fees, access permissions, or lesson completion status**, the change has become a significant business mutation. Re-evaluate the contract or separate recording into a non-safe request.

Practical rule: ask **"Can an automated system call this path to preview, index, or validate a cache without triggering a new business decision?"** If the answer is no, that endpoint must not implement the action with `GET`.

## 3. What Is Idempotency and How Does It Differ from Safe?

An operation is **idempotent** when sending **the same request** multiple times has an intended effect on server state equivalent to sending it once. This **does not mean every response must match**, or that the server skips logging requests.

Example:

~~~http
PUT /v1/users/usr_17/preferences HTTP/1.1
Content-Type: application/json

{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

If the API defines `PUT` as replacing this preference representation, resending the same content drives the resource to the same target state. Thus `PUT` is idempotent per HTTP semantics.

~~~http
DELETE /v1/saved-searches/ss_91 HTTP/1.1
~~~

`DELETE` is also idempotent in effect: resending must not delete additional resources. The first call may return `204 No Content`; subsequent calls may return `404 Not Found`. **Different response codes do not break idempotency.**

Conversely, the request:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

can create a new order **on every call** if the backend lacks duplicate prevention. Therefore `POST` is **not by default** idempotent, though a specific API can certainly make it idempotent via application mechanisms.

### Safe vs. idempotent

| Request | Safe | Idempotent | Explanation |
| --- | --- | --- | --- |
| `GET /orders/ord_517` | Yes | Yes | Read-only |
| `DELETE /saved-searches/ss_91` | No | Yes | Deletion has an effect, yet repeating does not delete other objects |
| `PUT /preferences` with same body | No | Yes | Writes a specific target state |
| `PATCH /counter` "increment by 1" | No | Not by default | Sending twice can add 2 |
| `PATCH /preferences` "set language=vi" | No | Can be designed idempotent | Depends on syntax and server application |
| `POST /orders` create new | No | Not by default | Repeating can create multiple orders |

**Caution:** HTTP-level idempotency does not solve all concurrency bugs on its own. A `PUT` with an `If-Match` precondition can return `412 Precondition Failed` on retry once the version changes. Semantic effect properties must be distinguished from whether every response succeeds.

## 4. Why Is Mutating GET Especially Dangerous?

A `GET` request can be generated or resent by many components without **the user intentionally commanding a business action**.

~~~mermaid
flowchart TD
    U["User opens a page containing a link"] --> B["Browser / application"]
    B --> P["Link preview / prefetch / crawler"]
    B --> C["Cache / proxy / monitoring"]
    P --> G["GET /orders/ord_517/cancel"]
    C --> G
    G --> X["Bad handler: changes order status"]
    X --> Y["Unintended order cancellation"]
~~~

Depending on the environment, parties may send GET for:

- **Link previews:** chat apps fetch URL metadata before the recipient opens it.
- **Prefetch or prerender:** browsers/frameworks preload a page or resource likely to be visited.
- **Crawlers and indexers:** indexing systems follow discovered links.
- **Health checks or monitoring:** ops systems test-call URLs to check availability.
- **Cache validation or reload:** libraries/proxies check resources multiple times.
- **Retries:** clients or network layers resend idempotent read requests after transient errors.

Not every component always calls every GET automatically; the risk is that **the protocol permits it and the ecosystem routinely assumes GET is safe**. Designing a side-effecting GET makes unintended behavior possible.

### Scenario: "cancel order" link in an email

Suppose an email sent to staff contains the link:

~~~text
https://api.example.com/v1/orders/ord_517/cancel
~~~

If opening the URL via GET directly cancels the order, a security link scanner or preview renderer can accidentally trigger the action. Adding `?confirm=true` **does not fix the problem**: the method is still GET and the query is just data.

A safer design:

1. `GET /orders/ord_517` or a preview page only **reads status and cancellation eligibility**.
2. The user performs an explicit action in the UI.
3. The client sends a non-safe request, e.g., `POST` creating a **cancellation request** or a valid `PATCH` operation.
4. The backend validates tokens, permissions, status, idempotency, and returns a meaningful outcome.

An HTML page can use GET to **render a confirmation form**, yet the business-mutating request must be its own appropriate method.

## 5. Mutating GET Also Complicates Security

The problem is not just crawlers. When cookies attach automatically during browsing, a link or embedded resource on another page can trigger requests to a state-changing GET endpoint, depending on cookie policies, browsers, and CSRF protections applied.

Bad endpoint example:

~~~http
GET /v1/accounts/me/change-email?to=other@example.com HTTP/1.1
Cookie: session=<session-cookie>
~~~

Updating an email is a write action requiring **authentication, authorization, re-authentication when appropriate, and CSRF defense in cookie contexts**. Switching to `POST` does not automatically stop CSRF; cookie-based APIs still need appropriate protections (such as CSRF tokens, Origin/Referer checks where appropriate, and SameSite policies). Yet using GET for business mutations **contradicts the safety principle**, rendering an important defense layer ineffective.

Key points to remember:

- **Never treat knowing a URL or ID as permission to act**: always check permission on the specific resource.
- **GET is not a place to pass secret tokens in query parameters**: URLs easily show up in logs, history, and intermediaries.
- **Never use GET to "run commands hidden in the path"**: the endpoint name does not alter the method's meaning.
- **CSRF defense must consider the auth scheme**: cookies differ from bearer tokens sent in headers; do not assume an endpoint is secure merely by changing methods.
- **Control post-retry effects**: payments, emails, reservations, and shipments must detect duplicate write requests.

## 6. What Capabilities Are Lost by Using POST for Everything?

Look at an "everything uses POST" API:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{
  "action": "getOrder",
  "orderId": "ord_517"
}
~~~

It **can function technically**. Yet because URL and method fail to reflect resource and intent, clients and intermediaries lose useful signals.

| Concern | With Proper Methods and Resource URIs | With Everything Funneled Into POST |
| --- | --- | --- |
| Reading resources | `GET /orders/{id}` is clear | Must parse body `action=getOrder` |
| HTTP caching | GET/HEAD have widely supported cache models per caching rules | POST can also be cached under specific HTTP conditions, yet common support and configuration are far more limited |
| Retries | GET/HEAD/PUT/DELETE have idempotent semantics | POST is not idempotent by default; needs extra rules per action |
| Monitoring | Easy to group by method and route | A single route hides operation types |
| Authorization | Policies attach cleanly by route, method, and resource | Gateways must inspect bodies or push all logic to backend |
| API documentation | Easier to distinguish resources and operations | Must custom-document dispatcher and body variants |
| HTTP tooling | Browsers, proxies, and SDKs have built-in GET, cache, conditional request rules | Equivalent features usually require custom engineering |
| Compatibility | Adding optional fields or new endpoints isolates impact | Changing dispatcher can affect many actions on one endpoint |
| Errors | Status codes and routes express situations clearly | Prone to `200` with `success=false` patterns everywhere |

**Do not claim POST "can never be cached."** HTTP has mechanisms permitting caching certain POST responses when proper metadata and specific conditions hold; however, in typical APIs, `GET` remains the easiest and most interoperable choice for **retrieving resources**.

### The same read operation can be written more clearly

Instead of:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{"action":"getOrder","orderId":"ord_517"}
~~~

you can use:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
~~~

For collections:

~~~http
GET /v1/orders?status=confirmed&limit=20 HTTP/1.1
Accept: application/json
~~~

Resource name, filters, and method suffice for readers to grasp intent without inspecting a dispatcher's JSON body.

### Using POST for everything creates operational observability gaps

If every request is `POST /v1/execute`, a "latency by endpoint" dashboard mixes fast lookups with slow invoice-generation tasks. Operations teams have to rely on the `action` field in the body or custom metadata, increasing the risk of logging sensitive data and complicating API gateway policies.

Instead, organizing routes by resource and method separates them cleanly:

~~~text
GET    /v1/orders/{orderId}
GET    /v1/orders
POST   /v1/orders
PATCH  /v1/orders/{orderId}
DELETE /v1/saved-searches/{searchId}
~~~

Systems still need traces, metrics, and error codes; methods/URIs **do not replace observability**, yet provide a helpful structure for organizing it.

## 7. When Is POST the Right Choice?

Avoiding "POST for everything" does not mean avoiding POST. This method fits when asking the target resource to **process a representation per semantics defined by that resource itself**, especially for creation and business actions.

### Creating an item in a collection

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku":"SKU-RED-01","quantity":2}
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "draft"
}
~~~

`201 Created` and `Location` help the client locate the new resource. If the request processes asynchronously without yet producing a final result, `202 Accepted` with a task-tracking URI may be better.

### A business command with clear semantics

Suppose an API chose a **confirmation request** model instead of directly editing the `status` field:

~~~http
POST /v1/orders/ord_517/confirmation-requests HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{"requestedBy":"usr_17"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord_517/confirmation-requests/cr_31
Content-Type: application/json

{
  "id":"cr_31",
  "status":"pending"
}
~~~

Here a **confirmation request** has its own ID and lifecycle; POST creating the request resource is natural. If confirmation is an immediate operation needing no separate request object, the API can choose an explicit command endpoint like `POST /orders/{id}:confirm` per published convention, or update state via `PATCH` with precondition checks. What matters is **a clear business model**, not avoiding the word "confirm" at all costs.

### Complex queries that do not fit into a query string

Sometimes clients need to submit very large filter trees or complex search inputs:

~~~http
POST /v1/orders/search HTTP/1.1
Content-Type: application/json

{
  "filters": {
    "statuses": ["confirmed","fulfilled"],
    "period": {
      "from": "2026-11-01",
      "to": "2026-11-30"
    }
  },
  "sort": [
    {"field":"createdAt","direction":"desc"}
  ]
}
~~~

This is where POST **can be reasonable** for a complex read operation if the contract explicitly states **zero business write effects**. However, it still does not make POST a safe method under HTTP semantics for intermediaries. Tools outside the app cannot infer from the method that this is a read-only query, and standard HTTP caching may be hard to utilize.

Alternatives depending on needs:

- Use `GET /orders` with short, clear query parameters for ordinary filters.
- Use `POST /order-search-jobs` to create a **search job resource** when processing takes long and results can be queried.
- Use POST with a well-defined query schema when filters are genuinely complex, while documenting timeouts, business safety, idempotency, and pagination.

**Never put a JSON body in GET expecting all clients/proxies/servers to understand it identically.** Content in GET has no universally defined semantics to alter the retrieved target; relying on GET bodies reduces interoperability and creates risks across intermediaries.

### True RPC APIs

An RPC protocol over HTTP can consistently use POST for function/command calls. This is an **intentional architectural choice**, not automatically "wrong" if the system understands and accepts the trade-offs. The issue is advertising an API as resource-oriented while dumping everything into `POST /execute` without clear semantics, retries, error handling, and operational constraints. With RPC, all of those must be designed inside the RPC contract.

## 8. Choosing PUT, PATCH, and DELETE by Mutation Meaning

Not every write operation should switch from GET to POST. When resources are clearly identified, other methods express intent more accurately.

### PUT: setting state at a known URI

~~~http
PUT /v1/users/usr_17/preferences HTTP/1.1
Content-Type: application/json

{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

For example, the API defines `PUT` to replace the entire writable representation of preferences. `PUT` is semantically idempotent: resending the same data drives the resource to the same state. The contract must define which fields are writable, how missing fields are handled, and whether creating a new resource at the target URI is allowed.

### PATCH: partial update

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote":"Deliver after 5 PM"
}
~~~

JSON Merge Patch has specific rules for `null`, arrays, and omitted values; do not equate it with all PATCH forms. `If-Match` helps prevent overwriting concurrent changes when the API supports ETag; if version changed, the server can return `412 Precondition Failed`.

**PATCH is not idempotent by default.** For example, a patch like "increment quantity by 1" sent twice produces a different effect than sent once. Evaluate **patch format and actual business semantics**.

### DELETE: removing a resource when permitted

~~~http
DELETE /v1/saved-searches/ss_91 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 204 No Content
~~~

`DELETE` requests removing the resource's association at the target URI per HTTP semantics; it **does not compel the backend to hard-delete a physical record**. APIs can use soft deletes, retain history, or apply retention rules. If an order cannot be deleted due to accounting obligations, never expose `DELETE /orders/{id}` just to "complete CRUD." Choose business operations like order cancellation while preserving required history.

### Quick write comparison

| Intent | Usually Suitable Method | What Else Must Be Published |
| --- | --- | --- |
| Create new order, server-assigned ID | `POST /orders` | Idempotency, `Location`, duplicate checks |
| Set preferences at a fixed URI | `PUT /users/{id}/preferences` | Replacement rules, read-only fields, versioning |
| Edit delivery note | `PATCH /orders/{id}` | Patch format, edit permissions, ETag, conflicts |
| Delete saved filter | `DELETE /saved-searches/{id}` | Soft/hard delete, permissions, absent-resource errors |
| Submit cancellation request with lifecycle | `POST /orders/{id}/cancellations` | Request states, retries, tracking |
| Read order status | `GET /orders/{id}` | Read permissions, caching, ETag |

Not every REST API must support all four write methods. Permissions and business lifecycles determine which operations truly exist.

## 9. How Mutating GET Causes Cache and Prefetch Bugs

Caches and many libraries rely on HTTP rules to decide when responses may be stored, refreshed, and reused. GET/HEAD are typically the foundation of data-read flows.

If designed as:

~~~http
GET /v1/inventory/reserve?sku=SKU-RED-01&quantity=1 HTTP/1.1
~~~

and the server actually **reserves one unit of inventory**, broken behaviors can emerge:

- A prefetch triggers stock reservations the user never decided on.
- A repeated GET reserves additional stock.
- A cache serves a stale GET response while the client thinks a new reservation succeeded.
- A monitoring system calls the endpoint as a "health check," accidentally draining inventory.
- A request retried as a read operation creates a new write effect.

The problem is not solved merely by `Cache-Control: no-store`. Cache headers may restrict storing responses yet **do not make GET an appropriate write method**, and do not stop crawlers, prefetchers, or retries from automatically calling the endpoint.

### Redesign as a reservation resource

~~~http
POST /v1/inventory-reservations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cart-441-reserve-1

{
  "sku":"SKU-RED-01",
  "quantity":1,
  "cartId":"cart_441"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/inventory-reservations/res_88
Content-Type: application/json

{
  "id":"res_88",
  "status":"active",
  "expiresAt":"2026-11-27T10:30:00Z"
}
~~~

The contract clearly specifies this is a **reservation resource with a lifecycle**: creation, expiration, release, and reconciliation. The client gets a URI to read status when unsure whether creation succeeded. `Idempotency-Key` only works if the server actually implements key storage and duplicate prevention.

Notably, **GET to read the reservation** is completely valid:

~~~http
GET /v1/inventory-reservations/res_88 HTTP/1.1
~~~

The distinction does not come from the word "reservation," but from **the method and requested effect**: reading existing state differs from creating a new stock reservation.

## 10. POST for Everything Complicates Retries and Deduplication

Suppose a system has an endpoint:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{"action":"getOrder","orderId":"ord_517"}
~~~

and another request:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{"action":"capturePayment","paymentId":"pay_93"}
~~~

From the outside, **both are POST**. A generic proxy or HTTP client cannot tell from the method that the first is read-only while the second can charge money. If configured to "retry all POSTs on timeout," payment requests may execute twice. If forbidding retries on all POSTs, query operations lose ordinary resilience.

With a resource-oriented API, the method does not solve everything yet gives the right signal:

~~~text
GET  /v1/orders/ord_517             → read operation
POST /v1/payment-captures             → create capture command/object
GET  /v1/payment-captures/{captureId} → look up outcome
~~~

When a payment times out, the client still needs **a transaction ID or idempotency key** to reconcile. Using POST here is right, yet **POST has no automatic deduplication**.

### Scenario of response lost after commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Payment API
    participant D as Data store
    C->>G: POST /payment-captures + Idempotency-Key
    G->>P: Forward request
    P->>D: Record capture cap_81
    D-->>P: Commit succeeded
    Note over G: Upstream timeout
    G-->>C: 504 Gateway Timeout
    P--xG: 201 Created arrived too late
    C->>G: Retry same key, same payload
    G->>P: Forward
    P-->>G: Return recorded capture cap_81 result
    G-->>C: Corresponding result
~~~

`504` **does not prove capture never ran**. Thus the contract must specify idempotency key retention, uniqueness scope, same-key/same-payload outcomes, same-key/different-payload errors, and transaction lookup. These are **application-level** guarantees, not default properties of HTTP POST.

## 11. Choosing the Right Method Supports Clearer Error Codes

A "POST for everything" API often returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "message":"Order not found"
}
~~~

This causes HTTP clients, monitoring, and retry mechanisms to treat requests as successful even when the actual operation failed. When querying order `ord_unknown`, the contract is usually clearer using:

~~~http
GET /v1/orders/ord_unknown HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/order-not-found",
  "title":"Order not found",
  "status":404,
  "code":"ORDER_NOT_FOUND"
}
~~~

`application/problem+json` is a structured HTTP error representation model; `code` is an illustrative application extension field.

Error codes must be distinguished per contract:

| Scenario | Usually Suitable HTTP Code | Notes |
| --- | --- | --- |
| Method not supported on resource | `405 Method Not Allowed` | `405` responses **must** include `Allow` listing supported methods per protocol |
| No valid token | `401 Unauthorized` | Do not confuse with `403` |
| Valid token yet insufficient object permission | `403 Forbidden` or `404` per policy | Never leak another tenant's data |
| Resource URI does not exist | `404 Not Found` | Distinguish from an empty collection |
| Malformed body or query syntax | `400 Bad Request` | Provide structured error |
| Syntactically valid content violating published rules | `422 Unprocessable Content` or `400` per convention | Consistent across endpoints |
| Write state conflict | `409 Conflict` | E.g., cancelling a completed order |
| `If-Match` unsatisfied | `412 Precondition Failed` | Supports optimistic concurrency where applicable |
| Limit exceeded | `429 Too Many Requests` | May include `Retry-After` |
| System or upstream temporarily failing | `503` or `502`/`504` by error source | Safe, bounded retries |

### Transparent `405` example

~~~http
GET /v1/orders/ord_517/cancellations HTTP/1.1
~~~

If the API only allows creation and disallows listing via that URI, it can return:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: POST
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/method-not-allowed",
  "title":"Method not allowed",
  "status":405
}
~~~

The `Allow` list must reflect methods actually supported. If a URI supports GET, HEAD typically has related semantics per HTTP, though details follow implementation and contract. Do not send `405` when the path actually does not exist or is undisclosed by API policy; authentication, resource hiding, and method advertisement must align.

## 12. Do Not Confuse GET with HEAD, OPTIONS, and Automated Mechanisms

HTTP has methods often generated by tools or intermediaries:

- **`HEAD`:** same read purpose as GET yet response has no body; useful for fetching metadata.
- **`OPTIONS`:** queries resource communication capabilities; also used by browsers in many CORS preflight situations.
- **`GET`:** treated by the ecosystem as a safe and idempotent operation.

If an app puts business mutations inside a GET handler, frameworks "sharing logic" for HEAD or cache revalidation can produce unintended behavior if implemented carelessly. Normally **HEAD must not cause write effects that GET is forbidden from causing**. A browser OPTIONS preflight must likewise never trigger business logic just because it hits the same path.

### Do not use "GET to logout" as a side-effecting task

A `GET /logout` link often appeared in legacy web apps. Yet ending a session alters authentication state, and visiting the link via prefetch/link preview can cause unexpected effects. In API design, model session revocation via a non-safe operation, such as `DELETE /sessions/current` when matching the contract, or `POST /logout` in web designs with full CSRF protection. Also ensure the session is revoked per security policy.

## 13. Table for Fixing Common Bad API Design Patterns

| Initial Design | Main Flaw | Usually Better Redesign |
| --- | --- | --- |
| `GET /deleteOrder?id=ord_517` | GET causes delete effect | `DELETE /orders/ord_517` **only if business allows deletion**; or `POST /orders/ord_517/cancellations` to request cancellation |
| `GET /sendInvoice?orderId=ord_517` | GET sends emails/documents | `POST /invoice-deliveries` or stateful issuance operation |
| `GET /pay?amount=100000` | GET triggers payment | `POST /payments` with deduplication and reconciliation |
| `GET /users/usr_17/enable` | GET changes permissions/status | `PATCH /users/usr_17` per permission rules, or separate activation request |
| `POST /getOrder` | POST used for simple lookup | `GET /orders/{orderId}` |
| `POST /listProducts` | POST used for simple listing | `GET /products?limit=...&cursor=...` |
| `POST /updatePreferences` | Unclear whether replace or partial update | `PUT /users/{id}/preferences` or `PATCH` per schema |
| `POST /deleteFavorite` | Deletion does not express the resource | `DELETE /favorites/{favoriteId}` if stable ID exists |
| `POST /execute` + `action=createOrder` | Dispatcher hides the resource | `POST /orders` |
| `POST /execute` + `action=searchComplex` | Possibly reasonable yet lacks clear contract | `POST /orders/search` with schema/limits, or `search-jobs` resource if long |

Paths in the right column are **design options**, not mechanical rules. An API may have different policies for cancellations, soft deletes, async jobs, permissions, and resource identifiers.

### Consistent naming rules

Use **nouns for resources** and let the method describe the operation:

~~~text
GET    /v1/orders/{orderId}
GET    /v1/orders
POST   /v1/orders
PATCH  /v1/orders/{orderId}
GET    /v1/cancellation-requests/{requestId}
POST   /v1/cancellation-requests
~~~

Using verbs in URIs does not automatically make an API wrong, yet endpoints like `GET /doSomething` carry special risk if the task is unsafe. What must be verified is **the actual semantics conveyed by the HTTP method**.

## 14. Method Choice Also Affects Caching and Versioning

An API using GET with proper semantics can use HTTP mechanisms to optimize reads:

~~~http
GET /v1/products/sku_17 HTTP/1.1
Accept: application/json
If-None-Match: "product-7"
~~~

If the representation has not changed and conditions hold:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-7"
Cache-Control: private, max-age=60
~~~

`304` has no body; the client uses its valid stored representation. `ETag` and conditional requests reduce bandwidth, yet cache policies must fit data sensitivity and access control. Never arbitrarily apply shared caching to per-tenant order/payment details.

Using `POST /execute` for reads makes standard conditional GET hard to apply naturally. If a system genuinely needs speed and caching for frequent queries, re-evaluate the resource model and access pattern.

### Methods and legacy client compatibility

When migrating an old API from `POST /getOrder` to `GET /orders/{id}`, **never assume partner clients will switch methods automatically**. This is a potentially breaking contract change. Plan:

1. Publish the new endpoint with schema, error, security, and cache definitions.
2. Ensure the new endpoint returns the same business objects/canonical IDs.
3. Allow a parallel-run period if needed and permitted.
4. Measure clients still calling the old endpoint; announce deprecation and sunset dates.
5. Test redirects/aliases carefully, as not every POST-to-GET conversion works via arbitrary redirects.
6. Retire the old endpoint only once contracts and integrators have migration plans.

The goal is improving HTTP semantics **without causing widespread outages for live clients**.

## 15. How to Evaluate Whether an Endpoint Uses the Right Method

A decision flow can be used:

~~~mermaid
flowchart TD
    A["An integration need"] --> B{"Does client only need to read data<br/>and request no business effects?"}
    B -->|"Yes"| C["GET; HEAD if only metadata needed"]
    B -->|"No"| D{"Does client want to create a request/resource<br/>in a collection?"}
    D -->|"Yes"| E["POST to collection"]
    D -->|"No"| F{"Does client set/replace<br/>full state at a known URI?"}
    F -->|"Yes"| G["PUT per contract"]
    F -->|"No"| H{"Does client update<br/>part of a resource?"}
    H -->|"Yes"| I["PATCH with clear patch format"]
    H -->|"No"| J{"Does client request removing a resource?"}
    J -->|"Yes"| K["DELETE if business permits"]
    J -->|"No"| L["Review command, job,<br/>or business resource model; may use POST"]
~~~

This is a **suggested flow**, not an automatic decision rulebook. For example, if the server allows creation at a client-chosen URI, `PUT` can fit; a read-only task with massive filters still sometimes uses `POST`; a cancellation with an approval workflow should be modeled as a request resource rather than direct deletion.

Before publishing a method, answer in order:

1. **Does the business intent modify data?** If yes, exclude GET/HEAD.
2. **Is there an identifiable resource or a request with its own lifecycle?** If yes, model stable IDs and URIs.
3. **If resent, do effects multiply?** Analyze idempotency and idempotency-key needs.
4. **What if the response is lost after server commit?** Need a lookup or reconciliation endpoint.
5. **Can cache/prefetch trigger side effects?** Read endpoints must truly be safe.
6. **Can consumers use standard HTTP libraries and common SDKs?** Consider interoperability through proxies/gateways.
7. **Do error codes distinguish bad input, lack of permission, conflict, and transient failures?**
8. **Will existing clients break contracts if methods/URIs change?**

## 16. Testing HTTP Methods and Preventing Unintended Effects

A test confirming only "endpoint returns `200`" is insufficient. Especially for sensitive write operations, check **pre/post-request state** and **execution count of business effects**.

| Test Scenario | Action | Expectation |
| --- | --- | --- |
| GET resource multiple times | Send identical GET 5 times | Causes zero client-requested business changes |
| Prefetch/link preview | Third-party system visits read URL | Does not cancel, email, charge, or create transactions |
| HEAD resource | Send appropriate HEAD | No response body, no business change |
| GET with `?delete=true` | Call read endpoint | Query must not trigger write action |
| POST create after timeout | Server commits yet client loses response | Retry with same idempotency key creates no duplicate resource per contract |
| PUT same representation | Send identical PUT multiple times | Target state remains stable |
| Increment-style PATCH | Repeat request | Clearly evaluate non-idempotency and safeguards |
| Repeated DELETE | Send DELETE twice | Creates no extra deletion effect; response may differ |
| Unsupported method | Send unsupported method | Appropriate `405` and `Allow` when resource exists per policy |
| Gateway retry | Simulate upstream timeout on first attempt | Does not double-charge/duplicate orders |
| Auth and tenant | Use token lacking permission | Never affects another user's resource |
| Cache validation | Send `If-None-Match` on GET | Consistent `304`/`200`, no side effects |
| Browser CORS | Browser sends OPTIONS preflight | Triggers no business logic; accurate CORS config |

Run end-to-end tests through actual gateways/proxies, because handler-only unit tests miss retry, cache, or request-rewrite configs in intermediary layers.

### Distinguishing retrying "the same request" from retrying "a new intent"

Two requests with identical bodies are **not necessarily one business intent**. For example, a customer genuinely wanting to place two separate orders for the same product sends identical bodies yet needs two orders. An idempotency key distinguishes **a retry of the same intent** from **a new creation intent**, when issued and managed properly.

Conversely, the same idempotency key with a different body must be handled as an **inconsistency error** per contract, never silently reusing the prior call's data or creating another transaction.

## 17. Practice Questions

**Scenario A — Action-triggering link**

A notification email contains `GET /v1/orders/ord_517/approve`. A link-preview system fetches the URL and the order gets approved before staff even read the email. What went wrong?

**Hint:** The endpoint used GET for an unsafe action. Separate the read/preview step from an intentional confirmation request using a write method, check permissions, defend against CSRF if using cookies, and enforce business idempotency.

**Scenario B — Merely swapping GET for POST is not enough**

A system changes an order-deletion endpoint from `GET /deleteOrder?id=...` to `POST /deleteOrder`. Is the design now ideal?

**Hint:** At least it avoids a GET safety violation. Yet it still must clarify **delete vs. cancel**, allowed order states, permissions, repeated-submission outcomes, URL/ID for reconciliation, and whether `DELETE /orders/{id}` or a cancellation request resource should be used.

**Scenario C — POST to read data**

An API handles order lookups via `POST /execute` with `{"action":"getOrder","id":"ord_517"}`. What drawbacks are worth considering?

**Hint:** Hard to leverage conditional GET and natural caching, proxies cannot classify reads by method, route telemetry gets lumped together, and retry policies become bespoke. A `GET /orders/{id}` is usually simpler.

**Scenario D — Must POST never be retried?**

A client sends `POST /payments`; the server charges money yet the response is lost. The API has a stable idempotency key, stores outcomes by key, and has a reconciliation endpoint. Can it be resent?

**Hint:** It can retry **same key, same payload** per published rules, within time windows and error policies. POST is not idempotent by default, yet APIs can design mechanisms making retries safe.

**Scenario E — Idempotent DELETE yet second call returns 404**

A client deletes `/saved-searches/ss_91`, receiving `204` first and `404` second. Did the server violate idempotency?

**Hint:** Not necessarily. Idempotency evaluates intended effect on resource state, not requiring identical response codes.

**Scenario F — Very complex search**

A client needs to search millions of transactions with a condition tree tens of KB long. GET with long query strings is impractical. Must it be forced into GET to be "proper REST"?

**Hint:** No. POST for a well-defined search operation or creating a search-job resource can be appropriate. The contract needs to state business-level read-only semantics, limits, pagination, timeouts, retries, and HTTP caching trade-offs.

## 18. Pre-Deployment API Review Checklist

- [ ] No `GET`/`HEAD` intentionally creates, edits, deletes, charges, grants permissions, or sends business commands.
- [ ] Read endpoints have clear resource paths and use `GET` where suitable; simple queries are not dumped into `POST /execute`.
- [ ] Distinguished **safe** and **idempotent**; did not equate "identical responses" with idempotency.
- [ ] `POST` is used intentionally for creating resources, jobs/commands, or complex queries with clear justification.
- [ ] `PUT`/`PATCH`/`DELETE` are chosen by update semantics and business lifecycle, not just endpoint names.
- [ ] Authorization is enforced per resource, tenant, and operation; never relying on the caller knowing the URL.
- [ ] Proper CSRF defense exists if cookies are used for writes; changing methods is not treated as the sole safeguard.
- [ ] Data-creating POSTs or sensitive actions have deduplication/reconciliation on timeout.
- [ ] Retries across client/gateway/mesh are bounded and do not multiply business effects.
- [ ] Responses have status codes, `Location`, ETags, and error schemas matching published behavior.
- [ ] Unsupported methods are handled properly, including `405`/`Allow` where appropriate.
- [ ] Cache/prefetch/conditional requests never trigger unintended data modifications.
- [ ] Versioning and migration plans exist when fixing mis-methoded endpoints already used by clients.
- [ ] Tested repeated requests, post-commit lost responses, cache/proxy retries, and cross-tenant access permissions.

## Key Takeaways

**`GET` is a safe-read promise, not a convenient way to run commands.** A GET that intentionally alters business state can be invoked by crawlers, prefetchers, cache validation, monitoring, or retries without user intent to act. **`POST` for everything also throws away vital semantic signals**: clients, proxies, and HTTP tools struggle to know which calls are reads, which are writes, how to retry, and what to cache.

Resilient integration API design starts with **resources and business intent**, then chooses **GET/HEAD for reads**, **POST for creation/processing requests where appropriate**, **PUT/PATCH for updates**, and **DELETE for removing permitted resources**. When complemented by idempotency, authorization, error codes, caching, and post-timeout reconciliation, HTTP methods truly become a useful part of the communication contract between systems.
