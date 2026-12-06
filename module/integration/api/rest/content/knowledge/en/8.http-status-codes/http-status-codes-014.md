# Choosing the Right Status and Avoiding Turning Every Result into HTTP 200

## 1. Status Codes Are Part of the Contract, Not Decoration

In a REST API, the **HTTP status code** tells clients, gateways, proxies, caches, and observability systems **the outcome of processing the request at the HTTP protocol level**. The response body supplies data or extra details. Both layers must stay **consistent**.

A response like the following easily causes confusion:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found"
}
```

Clients checking only status think the request **succeeded**, while the payload declares failure. Dashboards tracking `2xx` rates may report a healthy system; retry/caching/monitoring tools may react incorrectly. Such a contract forces every client to inspect a custom `success` flag and discards standard HTTP semantics.

When a client requests an order by a specific ID and the resource does not exist, a typical response is:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order was not found.",
  "code": "ORDER_NOT_FOUND"
}
```

**Status is the primary outcome classification channel.** Structured error payloads remain useful, yet serve to **clarify** the status rather than replace it.

This lesson belongs to the **Status Codes** chapter of the **INTEGRATION_API_REST** module: designing REST APIs around resources, URIs, HTTP methods, and data contracts; applying pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent stacks.

### Learning Objectives

After this lesson, you will be able to:

1. Select the right HTTP class and code based on the **actual request processing outcome**.
2. Distinguish a business "no data" outcome from an HTTP error; justify `200`, `204`, `404`, or `422`.
3. Express resource creation, async processing, conditional updates, and retries with proper statuses/headers.
4. Avoid the `HTTP 200 + {"success":false}` pattern; design error responses with **Problem Details**.
5. Map exceptions to HTTP responses in Spring, document in OpenAPI, and write contract tests.
6. Explain how status codes affect caching, retries, security, monitoring, and operations.

## 2. Understanding the Five Status Classes Correctly

An HTTP status is a three-digit integer. The **first digit** identifies the response class.

| Class | General Meaning | Examples | What Clients Need to Understand |
|---|---|---|---|
| **1xx — Informational** | Interim response, request exchange continuing | `100 Continue`, `103 Early Hints` | Not yet the final outcome of the request |
| **2xx — Successful** | Request received, understood, and processed per matching semantics | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` | Handle success outcome; note 202 is not finished yet |
| **3xx — Redirection** | Further action/condition needed to use another URI or cached entry | `301 Moved Permanently`, `303 See Other`, `304 Not Modified`, `307 Temporary Redirect` | Follow redirect or conditional caching as appropriate |
| **4xx — Client Error** | Request cannot/will not be fulfilled due to client-side state or conditions | `400 Bad Request`, `401 Unauthorized`, `404 Not Found`, `409 Conflict` | Fix request, authenticate, resolve conflict, or throttle retries |
| **5xx — Server Error** | Server failed to fulfill an apparently valid request | `500 Internal Server Error`, `503 Service Unavailable`, `504 Gateway Timeout` | Handle system outage, failover, or bounded retries when safe |

Class names are directional only. When picking a code, evaluate **the exact semantics of each code**, the HTTP method, the target resource, and error-control conditions.

For example, `404` does not mean the server crashed; a path/resource simply does not exist. `409` does not mean malformed JSON; valid data conflicted with resource state. `503` does not apply to every thrown Java exception.

### Do Not Rely Solely on Exception Names

In code, a method might throw `IllegalArgumentException`, `OrderNotFoundException`, or `InventoryUnavailableException`. Exception names only help **after** identifying the failure's semantics: client sent invalid input, business state conflicted, dependency temporarily failed, or server hit an unexpected bug.

For example, an `IllegalArgumentException` caused by a server-side programming bug must never be mapped unconditionally to `400`; doing so blames the client and hides system bugs.

## 3. Workflow to Pick Status from Actual Outcome

```mermaid
flowchart TD
  A[Receive HTTP request] --> B{Request valid and authorized?}
  B -->|Malformed syntax or request| C[400 / 415 / 422 / 428 depending on case]
  B -->|Unauthenticated / unauthorized| D[401 / 403 / 404 per policy]
  B -->|Valid| E{Resource/current state permits?}
  E -->|Not found| F[404 / 410 when appropriate]
  E -->|Conflict/precondition failed| G[409 / 412]
  E -->|Yes| H{Can server process it?}
  H -->|Unexpected error| I[500 or 502/503/504 by role and fault]
  H -->|Yes| J{Business outcome?}
  J -->|Newly created| K[201 Created]
  J -->|Accepted for background processing| L[202 Accepted]
  J -->|Has representation| M[200 OK or fitting 2xx]
  J -->|Success, no body| N[204 No Content]
```

This diagram is a **reasoning aid**; certain checks may happen in different orders or yield more specific statuses. For instance, `GET` with matching cache validators can get `304 Not Modified`, while requests with valid `Range` can get `206 Partial Content`.

To choose accurately, ask in order:

1. **What is the client asking for?** Read data, create, update, delete, or launch a long-running job?
2. **Is the request valid and permitted?** Syntax, content type, authn/authz, and mandatory preconditions.
3. **Does current state satisfy conditions?** Resource exists, version matches, business rules allow?
4. **What did the server finish?** Created resource, applied change, merely queued job, or failed to process?
5. **What must body and headers say?** `Location`, `ETag`, `Retry-After`, `WWW-Authenticate`, `Cache-Control`, error format?
6. **What should the client do next?** Continue, poll status, fix payload, supply credentials, reload fresh version, wait, or safely retry?

## 4. The 2xx Class: Distinguishing Success Types

### 4.1 — 200 OK: Success with Appropriate Content

`200 OK` is commonly used when `GET` returns a resource representation, or `POST/PUT/PATCH` succeeds and the server returns the result in the body.

```http
GET /orders/123 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v5"
Cache-Control: private, no-cache

{"id":"123","status":"PAID","totalMinor":850000}
```

**HTTP 200 is right when the HTTP operation truly succeeded**, even if the business data reflects an unfavorable state. For instance, `GET /orders/123` returning `"status":"PAYMENT_FAILED"` is still `200` because the client successfully retrieved the order's representation. `PAYMENT_FAILED` describes the **resource's state**, not a failure of the GET operation.

Similarly:

```http
GET /orders?status=PAID HTTP/1.1
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"totalItems":0}
```

When a collection exists and the query is valid yet **yields zero items**, returning `200 OK` with an empty collection is standard. Never default to `404` for an empty list; `404` fits when a single target resource by ID genuinely does not exist.

### 4.2 — 201 Created: Resource Was Created

When `POST /orders` creates a new order and assigns an ID:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{"customerId":"42","items":[{"sku":"A1","quantity":1}]}
```

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`201 Created` indicates one or more resources were created. `Location` identifies the primary newly created resource URI when appropriate. If `PUT /profiles/42` is permitted to create at a client-chosen URI and the resource did not previously exist, `201` can also be right. Hence **never pick 201 solely because the method is POST**.

Do not return `201` if the process only **accepted a creation request** without actually creating the resource per published contract; `202 Accepted` fits that case better.

### 4.3 — 202 Accepted: Accepted, Not Yet Completed

When generating reports or migrating data takes a long time:

```http
POST /export-jobs HTTP/1.1
Content-Type: application/json

{"month":"2026-10","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /export-jobs/job-789
Content-Type: application/json
Retry-After: 5

{"jobId":"job-789","status":"QUEUED"}
```

`202` means the request **was accepted for processing**, while processing **may not have started or succeeded yet**. A job resource lets the client check:

```text
GET /export-jobs/job-789
200 OK
{"jobId":"job-789","status":"FAILED","reason":"SOURCE_UNAVAILABLE"}
```

Here `200` is right because **reading job status succeeded**. `FAILED` is the **terminal state of the job**. If the job contract exposes extra error/recovery details, document them clearly. Never equate `202` with "processed successfully"; clients must not see `202` and assume the report is already finished.

### 4.4 — 204 No Content: Success with No Body

A session deletion finishes with no representation needed:

```http
DELETE /sessions/s-123 HTTP/1.1
```

```http
HTTP/1.1 204 No Content
```

`204` signifies successful processing and **no response body**. Never send JSON like `{"success":true}` or serialized empty strings in a `204` body.

`204` also works when `PUT/PATCH` completes and the client does not need the new representation; when updated data is needed back, `200` with a body fits better.

### 4.5 — 205, 206, and Other 2xx Codes

- **205 Reset Content**: server asks the client to reset its document/input view; no content in response. Do not use as a default success code.
- **206 Partial Content**: returns a portion of **a representation per a valid range request** (e.g., downloading a byte slice of a large file), with appropriate Range/Content-Range headers. **Never use 206 just because an API paginates**; `GET /orders?page=2` normally stays `200`.
- **207 Multi-Status**: comes from WebDAV, not a general-purpose wrapper for arbitrary REST batch outcomes. If a batch API needs per-item status, define an explicit contract considering method semantics, overall status, and retryability.

## 5. The 3xx Class: Redirects and Conditional Caching

`3xx` statuses also carry semantics clients/proxies can handle automatically. Avoid turning every redirect into a `200` body containing `{"redirectTo":"/new"}` unless the API has a business reason to return configuration data.

| Code | Use When | Things to Note |
|---|---|---|
| `301 Moved Permanently` | Resource moved permanently to new URI | Clients may cache redirect; historical clients may convert methods |
| `302 Found` | Temporary redirect | Some clients historically convert POST to GET |
| `303 See Other` | Directs client to view result at another URI, usually via GET | Useful after POST to jump to a result resource |
| `307 Temporary Redirect` | Temporary redirect **preserving method** | Must handle body replay and idempotency for side-effecting requests |
| `308 Permanent Redirect` | Permanent redirect **preserving method** | Consider compatibility and caching behavior |
| `304 Not Modified` | Conditional GET/HEAD cache check confirms representation unchanged | **No response body**; enables reusing cached entry |

Conditional GET example:

```http
GET /orders/123 HTTP/1.1
If-None-Match: "order-v5"
```

```http
HTTP/1.1 304 Not Modified
ETag: "order-v5"
Cache-Control: private, no-cache
```

This response **is not an error**. A client holding the matching cached copy can reuse it after revalidation. No JSON body is sent; never replace `304` with `200 {"unchanged":true}`.

Caching also depends on `Cache-Control`, `Vary`, auth policies, data sensitivity, and other HTTP rules. `304` does not by itself authorize public caching of private data.

## 6. The 4xx Class: Request Fails API Conditions

Distinguish errors by **what the client must change to succeed**. A blanket rule like "on error return 400" leaves clients guessing whether to fix payloads, log in, or reload fresh state.

### 6.1 — 400 Bad Request and 422 Unprocessable Content

`400 Bad Request` usually fits when request syntax or structure is invalid, e.g., unparseable JSON or malformed parameters:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{"quantity":
```

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400,"detail":"Invalid JSON."}
```

`422 Unprocessable Content` fits when the server understands the media type and content syntax yet **cannot process instructions inside the content**, such as negative quantities, conflicting business fields, or constraint violations:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "Some fields are invalid.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {"field":"items[0].quantity","message":"Must be greater than 0"}
  ]
}
```

There is no rule forcing all Bean Validation errors to return `422`. Some APIs consistently use `400` for all request validation; what matters is **documented, consistent rules allowing clients to distinguish payload errors from system-state errors**. For instance, `quantity` errors may be 422 while unauthorized product access is 403/404.

### 6.2 — 401 Unauthorized: Missing or Invalid Authentication

Despite "Unauthorized" in the standard name, `401` in HTTP primarily tells clients they need **valid authentication credentials** for the resource.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{"type":"about:blank","title":"Unauthorized","status":401}
```

A `401` response needs `WWW-Authenticate` with an applicable challenge. Clients can re-login, refresh tokens via permitted flows, or supply proper credentials. Never return `200 {"message":"Token expired"}` on protected endpoints.

### 6.3 — 403 Forbidden: Identified Yet Not Permitted

When a client has a valid identity yet lacks permission to cancel an order:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"type":"about:blank","title":"Forbidden","status":403}
```

`403` means the server understands the request yet refuses to fulfill it. **Never advise retrying identically** to fix it. When hiding the existence of sensitive resources, servers may return `404` instead of revealing the resource exists.

### 6.4 — 404 Not Found and 410 Gone

`GET /orders/unknown-id` normally returns `404` when no matching representation exists at the target resource. `404` does not assert the resource will stay absent forever. `410 Gone` can be used when the server knows a resource once existed and is now permanently gone.

**Distinctions to keep:**

- `GET /orders/123` when ID does not exist -> usually `404`.
- `GET /orders?status=PAID` matching zero items -> usually `200` with `[]`/empty collection.
- `GET /orders/123` showing `"status":"CANCELLED"` -> still `200` if the resource exists and GET succeeded.
- `POST /orders/123/cancel-requests` when parent resource does not exist -> usually `404`.
- User lacking permission to know another's order exists -> may return `404` to avoid disclosing existence.

Never use `404` merely because a business query returned "no product recommendations"; per contract, that is normally a valid `200` with an empty list.

### 6.5 — 405 Method Not Allowed

If `/orders/123` supports `GET` yet forbids `DELETE`:

```http
DELETE /orders/123 HTTP/1.1
```

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
```

`405` says **the target resource exists yet does not support the sent method**. `Allow` must list supported methods on that resource per HTTP rules. Distinguish from `404` for non-existent URIs/resources, and `403` when the method is supported yet the caller lacks permission.

### 6.6 — 406 Not Acceptable and 415 Unsupported Media Type

- **406 Not Acceptable**: server cannot provide a representation satisfying `Accept` content negotiation and chooses not to send a default representation.
- **415 Unsupported Media Type**: payload uses a media type or content coding unsupported by the endpoint, e.g., sending `application/xml` to a JSON-Patch-only endpoint.

```http
PATCH /users/42 HTTP/1.1
Content-Type: text/plain

email=false
```

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported Media Type","status":415}
```

Do not map JSON parse errors to `415` when the media type was accepted and only the content syntax was broken; `400` fits that case.

### 6.7 — 409 Conflict: Resource State Conflicts with Operation

Example of a delivered order that cannot be cancelled:

```http
POST /orders/123/cancellation-requests HTTP/1.1
Content-Type: application/json

{"reason":"CUSTOMER_REQUEST"}
```

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Cannot request cancellation once the order is delivered.",
  "code": "ORDER_ALREADY_DELIVERED"
}
```

`409` fits conflicts caused by **current resource state**. It helps clients re-read new state, prompt users, or switch business flows. Never use `409` for every invalid payload; malformed fields still belong to `400/422`.

Creating a resource with an already-taken unique ID can return `409`; if an API supports idempotency keys and recognizes a replay of the same operation, it can return the prior outcome per contract **rather than necessarily returning 409**.

### 6.8 — 412 Precondition Failed and 428 Precondition Required

Two clients read resource v1. A updates to v2; B tries writing based on v1:

```http
PATCH /orders/123 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v1"

{"deliveryAddress":"Address B"}
```

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Failed","status":412}
```

**412** is returned when an HTTP precondition (such as `If-Match`) **evaluates false**. If the server requires every mutation request to carry a precondition and the client omits it, return **428 Precondition Required**.

Sending headers alone is not enough: checking version/ETag and persisting changes must be **one atomic storage operation** to prevent lost updates.

Both `409` and `412` involve conflicts, yet `412` is more accurate when the failure stems from **preconditions in request headers**. When business rules like "delivered order cannot be cancelled" are violated, `409` expresses that more clearly.

### 6.9 — 429 Too Many Requests

When a client exceeds request limits:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

`Retry-After` can be seconds or a valid HTTP-date; it hints **when to try again** without guaranteeing the next call succeeds. Quotas and backoff policies must be clearly published. If the whole service is overloaded or under maintenance, `503 Service Unavailable` fits better than `429` for a single client's rate limit.

## 7. The 5xx Class: Errors When the Server Cannot Fulfill Requests

**Never wrap 5xx inside 200** just to hide errors from clients. Doing so breaks availability metrics, incident alerting, and infrastructure error handling.

| Code | When Appropriate | How to React |
|---|---|---|
| **500 Internal Server Error** | Server hit unexpected condition with no more specific code | Log trace, hide stack trace; investigate bug |
| **501 Not Implemented** | Server lacks functionality required for the request, often unrecognized/broadly unsupported methods | Do not replace `405` for known methods disallowed at a URI |
| **502 Bad Gateway** | Component acting as gateway/proxy received invalid upstream response | Analyze dependency, apply controlled retries |
| **503 Service Unavailable** | Service temporarily unavailable due to maintenance/overload or similar | May include `Retry-After`; consider backoff/failover |
| **504 Gateway Timeout** | Gateway/proxy missed timely upstream response | Check deadlines/retries; do not replay side effects lacking idempotency |

An HTTP service calling an external API that times out must evaluate its **role** and contract. If truly acting as a gateway/proxy awaiting an upstream, `504` can fit; if executing direct business logic whose dependency is unavailable, `503` can make sense. There is no mechanical rule that "every dependency timeout must return 504."

### Never Leak Infrastructure Details in 5xx Errors

Wrong:

```json
{
  "success": false,
  "error": "SQLException at com.shop.internal.OrderDao:114; password=..."
}
```

Better:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/internal",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Unable to complete the request at this time.",
  "code": "INTERNAL_ERROR",
  "traceId": "req-8c91"
}
```

Stack traces, connection strings, SQL, tokens, and personal data must be safeguarded inside logs/telemetry per policy, never sent to clients. `traceId` lets support look up incidents without exposing sensitive content.

## 8. Lookup Table for Status by HTTP Method and Scenario

| Method / Operation | Outcome | Usually Appropriate Status |
|---|---|---|
| `GET /orders/123` | Resource exists, returns JSON | **200** |
| `GET /orders/123` | ID missing or must be concealed | **404** |
| `GET /orders?status=NEW` | Valid query, empty list | **200** + empty collection |
| `GET /orders/123` with validator | Content unchanged for `If-None-Match` | **304** |
| `HEAD /files/guide.pdf` | Valid metadata, no body | **200** or matching status |
| `POST /orders` | Order created and assigned URI | **201** + `Location` |
| `POST /report-jobs` | Job placed onto queue | **202** + job check mechanism |
| `POST /payments` | Valid payload violates business rules | **409** or **422** per fault/contract |
| `PUT /profiles/42` | Created at client-specified URI | **201** |
| `PUT /profiles/42` | Replaced successfully, returns representation | **200** |
| `PUT /profiles/42` | Replaced successfully, no body | **204** |
| `PATCH /orders/123` | Modified successfully, no body | **204** |
| `PATCH /orders/123` | Stale `If-Match` | **412** |
| `PATCH /orders/123` | Missing required `If-Match` | **428** |
| `DELETE /sessions/s-123` | Deleted successfully, no body | **204** |
| `DELETE /objects/9` | Accepted background deletion request | **202** |
| Any protected endpoint | No valid credentials | **401** + `WWW-Authenticate` |
| Any protected endpoint | Lacks permission to execute | **403** or **404** to conceal |
| Unsupported method on existing resource | `PUT` to read-only URI | **405** + `Allow` |
| Unsupported request body format | XML to JSON-only endpoint | **415** |
| Excessive requests | Exceeds quota/rate limit | **429** |
| Unexpected internal bug | Null dereference, unhandled exception | **500** |
| Service paused/overloaded | Cannot process right now | **503** |
| Gateway timed out awaiting upstream | Proxy-layer timeout | **504** |

**This table does not mean every endpoint must support all cases.** Contracts should pick the statuses actually possible given resources, business rules, and implementation behavior.

## 9. Business Errors vs. HTTP Errors: Avoiding Both Extremes

Two common skewed designs occur.

**Extreme 1: Every outcome is HTTP 200.**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"errorCode":"INSUFFICIENT_STOCK"}
```

If the client is **requesting to create an order** and the server rejects it due to low stock, the HTTP request **did not achieve order creation**. A `409 Conflict` or `422 Unprocessable Content` chosen per contract reflects reality far better, with `INSUFFICIENT_STOCK` in the error body.

**Extreme 2: Every unfavorable business state is an HTTP error.**

```http
GET /orders/123 HTTP/1.1
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"123","status":"REJECTED","rejectionReason":"PAYMENT_DECLINED"}
```

This is an **HTTP success**: retrieving order status succeeded. Replacing it with `500` or `409` merely because `status=REJECTED` destroys the API's ability to describe resource state accurately.

### Three Distinguishing Questions

1. **What is the request's operation?** Reading a resource or requesting a state change?
2. **Did the operation execute per contract or get rejected?** Successfully reading a "FAILED" status is still a success; a rejected creation request is not.
3. **What should the client do?** Display status, edit payload, log in, resolve conflict, or retry later?

A job resource in `FAILED` state is normally read with `GET -> 200`; a **create-job** request rejected due to invalid payload needs `4xx`, or `5xx` if the server cannot execute it. The difference lies in **the request being processed**, not in the word "FAILED."

## 10. Empty Results, Not Found, Conflict, and Validation: Edge Cases

| Scenario | Interpretation | Usually Appropriate Status |
|---|---|---|
| Search list returns zero matches | Valid resource set, query succeeded | `200` with `[]`/empty list |
| Fetch specific resource by invalid ID | Identified resource does not exist | `404` |
| Resource existed, known permanently gone | Permanently gone per server | Possibly `410` |
| Sending quantity `-1` | Payload violates content constraints | `400` or `422` per contract |
| Sending malformed JSON braces | Cannot parse syntax | `400` |
| Updating delivered order to `PENDING` | Business state conflict | `409` |
| Writing stale copy with `If-Match` | Precondition failed | `412` |
| Missing mandatory concurrency header | API requires precondition | `428` |
| Sending expired token | Lacks valid authentication | `401` |
| User lacks permission on resource | Request refused | `403`, or `404` to hide |
| Downloading generated, ready report | Reading authorized representation | `200`, or `206` on valid range request |
| Report job finished with zero rows | Job state/empty report rows are business data | `200` with appropriate state/data |
| Order created with pending payment | Order resource exists, payment incomplete | `201` creating order or `202` if only queued, per contract |

Distinguish **no data** from **no resource**. Clients can filter a list down to empty; that is normal. Yet `GET /orders/bad-id` cannot produce a representation of the requested resource.

## 11. Problem Details: Standardizing Error Responses Without Breaking Statuses

**Problem Details for HTTP APIs (RFC 9457)** provides a common structure for error responses, usually with media type `application/problem+json`. Core fields:

- `type`: URI identifying the problem type; `about:blank` denotes a generic problem tied to the HTTP status.
- `title`: short title for the problem type.
- `status`: HTTP code associated with the problem; must match the response status in normal cases.
- `detail`: specific description of this occurrence.
- `instance`: URI referencing this specific occurrence when helpful.

Extensions such as `code`, `traceId`, and `errors` belong to **the API's contract**, not mandatory standard members. Example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "Request contains invalid data.",
  "instance": "/problems/occurrences/req-8c91",
  "code": "VALIDATION_FAILED",
  "traceId": "req-8c91",
  "errors": [
    {"field":"items[0].quantity","message":"Must be greater than 0"},
    {"field":"shippingAddress.zip","message":"Invalid format"}
  ]
}
```

**Never send `status: 422` in the body with an HTTP status of 200.** That makes the two layers contradict each other.

### Rules for Designing Client-Friendly Errors

1. **Every error has an accurate status and stable app error code.** `status` drives HTTP handling; `code` drives specific business UI/logic.
2. **`type` identifies the error category**, remaining stable with documentation, especially for public clients.
3. **`detail` is for humans**, changeable in wording/language; clients must never parse `detail` strings for branching logic.
4. **Never include stack traces, SQL, raw tokens, or PII** in error responses.
5. **Include trace/correlation IDs** to locate logs; protect logs per policy.
6. **Never blindly map all exceptions to `200` or `400`**. Unexpected faults must be detected, logged, and returned safely.

### Do You Need One Envelope for Both Success and Errors?

An API may use a consistent wrapper for success data, e.g.:

```json
{"data":{"id":"123","status":"PAID"},"meta":{"traceId":"req-123"}}
```

Yet having `data`/`meta` is no reason to wrap errors in `200`. A clean approach:

- Success: `2xx` status with resource representation (or `204` without body).
- Error: `4xx/5xx` status and `application/problem+json` body.
- `304`, `1xx`, and bodyless responses obey their own HTTP rules.

## 12. Status, Caching, and Consistency

A danger of converting errors to `200` is that **caches may store error responses as valid representations** depending on headers and policy. This is especially hazardous for private data and transient faults.

- **200** on GET can be cached if cache rules permit; design `Cache-Control` and `Vary`.
- **304** is a cache validation response with no body, using matching validators.
- **404** and **410** are cacheable under HTTP rules; control lifetimes when resources can appear or change.
- **429** and **503** must clearly signal rate limits/temporary outages, optionally with `Retry-After`; do not assume they are cacheable.
- **204** and **304** have no response bodies; clients must not expect JSON.
- Authenticated/sensitive data requires strict cache settings, especially with shared caches.

Sensitive invoice example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"invoice-99","customerId":"42","amountMinor":600000}
```

`Cache-Control: no-store` instructs caches not to store the response; `private` restricts shared caches when cached. Concrete policies must fit data risk and operational needs.

## 13. Status, Retries, and Idempotency

Not every `5xx` can simply be replayed by clients. A `POST /payments` may have **already charged money** before the response dropped, or failed on a secondary logging step. Blind retries risk double-charging.

### Practical Rules

| Response / Situation | Usually Appropriate Client Action | Conditions |
|---|---|---|
| `400/422` | Fix request based on returned errors | Never retry identically |
| `401` | Authenticate/obtain fresh token via valid flow | Avoid token refresh loops |
| `403/404` | Do not retry identically to "fix" error | May need updated permissions or resource |
| `409` | Re-read state, handle conflict, or switch business flow | Never blindly retry |
| `412` | GET fresh state/ETag, decide whether to reapply | Do not overwrite others' edits |
| `429` | Honor `Retry-After`, backoff, and limits | Avoid retry storms |
| `503` | Backoff, failover, or show temporary outage | Retry only when semantically safe |
| `502/504` | Distinguish gateway faults; check deadlines | Side-effecting POSTs need idempotency |
| Connection lost/timeout before response | Unknown whether server processed | Never infer "unprocessed" from missing response |

### Using Idempotency Keys for Side-Effecting Operations

```http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-order-123-01

{"orderId":"123","amountMinor":850000,"currency":"VND"}
```

Deduplication mechanisms should bind the key to caller identity/tenant/operation scope and request payload, persist state durably, enforce atomicity, and define behavior when the same key arrives with a different payload. On identical replays, return the outcome per published contract instead of creating a new payment. When payload differs for the same key, `409 Conflict` or a documented error code can be returned.

**No status code by itself guarantees exactly-once** across systems. Idempotency, outbox/reconciliation, and incident handling must be built at the application/transaction layer, especially for payments or inventory.

## 14. Concurrent Updates: 409 vs. 412

In multi-client REST APIs, a very common bug is **lost updates**. Distinguish:

- **409 Conflict**: operation conflicts with current resource state/business rules. Example: cancelling a shipped order.
- **412 Precondition Failed**: HTTP condition sent in the request evaluated false. Example: `If-Match: "order-v5"` when resource is already v6.
- **428 Precondition Required**: server requires conditional requests and client omitted the precondition.

```mermaid
sequenceDiagram
  participant A as Client A
  participant B as Client B
  participant S as REST API
  participant D as Database
  A->>S: GET /orders/123
  S-->>A: 200, ETag v5
  B->>S: GET /orders/123
  S-->>B: 200, ETag v5
  A->>S: PATCH + If-Match v5
  S->>D: UPDATE ... WHERE version=5
  D-->>S: Updated to version 6
  S-->>A: 200/204 + ETag v6
  B->>S: PATCH + If-Match v5
  S->>D: UPDATE ... WHERE version=5
  D-->>S: 0 row updated
  S-->>B: 412 Precondition Failed
```

`ETag` can tie the read state to the write; it does not have to be a raw version number string. With `If-Match`, use proper validators and atomic storage updates. Never compare ETag strings in the controller and then run a separate unconditional SQL write, which leaves a race window.

## 15. Designing Errors with Java/Spring

Spring MVC supports setting statuses via `ResponseEntity`, annotations, and exception handlers. With Spring Framework 6 / Spring Boot 3, **`ProblemDetail`** supports representing errors under Problem Details.

### 15.1 Controller Returning Semantically Accurate Results

```java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(@PathVariable UUID id) {
        OrderView order = orders.findById(id); // throws OrderNotFoundException
        return ResponseEntity.ok().eTag(order.etag()).body(order);
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest request) {
        OrderView order = orders.create(request);
        return ResponseEntity
                .created(URI.create("/orders/" + order.id()))
                .body(order);
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(@PathVariable UUID id) {
        orders.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

Key points:

- Existing `GET` -> `200`; missing resource -> service throws exception so advice returns `404`.
- `POST` creates resource -> `201` and `Location`.
- Successful `DELETE`, no body needed -> `204`.
- No branch returns `200` with `success:false`.

`OrderService`, `OrderView`, `CreateOrderRequest`, and exceptions are illustrative abstractions to implement separately. Production apps also need auth, per-resource authorization, DTO validation, transaction management, and response choices for deleted resources.

### 15.2 Mapping Exceptions to ProblemDetail

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> onNotFound(OrderNotFoundException ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found."
        );
        p.setTitle("Order not found");
        p.setType(URI.create(
                "https://api.example.test/problems/order-not-found"));
        p.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.valueOf("application/problem+json"))
                .body(p);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> onConflict(
            OrderStateConflictException ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The order state does not allow this operation."
        );
        p.setTitle("Order state conflict");
        p.setType(URI.create(
                "https://api.example.test/problems/order-state-conflict"));
        p.setProperty("code", "ORDER_STATE_CONFLICT");

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(MediaType.valueOf("application/problem+json"))
                .body(p);
    }
}
```

This illustrates conceptual code organization; real execution requires defining exceptions and services, checking validation/auth/security handling, Spring version config, and infrastructure exceptions. `@Valid` errors will not automatically return `422` without configuring a matching handler.

### 15.3 Avoid Global Handlers Returning 200

Wrong design:

```java
@ExceptionHandler(Exception.class)
ResponseEntity<?> handleAny(Exception ex) {
    return ResponseEntity.ok(
        java.util.Map.of("success", false, "message", ex.getMessage()));
}
```

Every error gets turned into HTTP success, from validation exceptions to database connection failures. Worse, returning `ex.getMessage()` can leak sensitive details.

If adding a fallback handler for unexpected faults, it should:

1. Log in a controlled way with trace/correlation IDs while protecting PII.
2. Return `500` or an error-source-appropriate status, with generic ProblemDetail leaking no internals.
3. Let the framework/Spring Security handle auth, permission, media type, and validation errors per design.
4. Put the status on the actual HTTP response, not merely inside a DTO.

Illustrative fallback pattern (integrate carefully with existing exception mappings):

```java
@ExceptionHandler(UnexpectedServiceException.class)
ResponseEntity<ProblemDetail> onUnexpected(
        UnexpectedServiceException ex) {
    ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "Unable to complete the request."
    );
    p.setProperty("code", "INTERNAL_ERROR");
    return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .contentType(MediaType.valueOf("application/problem+json"))
            .body(p);
}
```

A custom exception here stands only for unexpected server errors. Never declare `@ExceptionHandler(Exception.class)` without understanding handler ordering and especially security filter exception flows.

## 16. OpenAPI: Publishing Statuses and Schemas Clearly for Clients

OpenAPI should list **every status actually returnable**, covering success, validation errors, not found, conflicts, authentication, and relevant system errors. Minimal documentation example:

```yaml
paths:
  /orders/{orderId}:
    get:
      summary: Retrieve an order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order retrieved successfully
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "401":
          description: Authentication required
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "404":
          description: Order not found
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"

  /orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Order created
          headers:
            Location:
              description: URI of the new order
              schema:
                type: string
        "400":
          description: Malformed request syntax
        "409":
          description: Business state conflict
        "422":
          description: Syntactically valid data that cannot be processed
        "503":
          description: Service temporarily unavailable
```

This is an illustrative **excerpt**, omitting `components.schemas` and `securitySchemes`, so it is not a complete OpenAPI spec. In real specs, declare success and error response schemas, headers (`ETag`/`Retry-After`/`WWW-Authenticate` where applicable), media types, methods, and security requirements.

Never document an API with only one response:

```yaml
responses:
  "200":
    description: "All outcomes return HTTP 200"
```

Doing so deprives client generators, contract tests, and API users of protocol-level branching.

## 17. Testing Statuses: Verify Real HTTP Responses

Tests must verify **HTTP status, body, headers, and system state**, not just one JSON field.

### Minimum Test Matrix

| Scenario | Expected | Additional Assertions |
|---|---|---|
| GET existing resource | `200` | Accurate body containing only authorized data |
| GET missing ID | `404` | Problem Details with right type/code, leaks no data |
| GET empty collection | `200` | Empty list matching schema |
| GET with still-valid ETag | `304` | No body, appropriate validator/cache headers |
| POST creation succeeded | `201` | `Location` points to new resource; persisted |
| POST background job | `202` | Tracking mechanism present, clear initial status |
| PATCH with stale `If-Match` | `412` | Resource not overwritten |
| POST malformed JSON | `400` | Consistent error body, not 200 |
| POST business-invalid payload | `422` or `409` per contract | No side effects on rejection |
| Missing credentials | `401` | Appropriate `WWW-Authenticate` |
| Unauthorized | `403` or `404` per policy | No cross-tenant data leak |
| Unsupported method | `405` | Accurate `Allow` |
| Exceeded rate limit | `429` | `Retry-After` if available, no duplicate effects |
| Unexpected server error | `500` | No stack trace leaked, trace ID present |
| Temporary dependency failure | `503` or role-appropriate code | Client knows retry/backoff policy |
| Successful DELETE | `204` | Response has no body |

### Spring MockMvc Test Examples

Examples assume controllers, test fixtures, services/mocks, and `mockMvc`/`orderId` are configured.

```java
mockMvc.perform(get("/orders/{id}", orderId))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId.toString()));

mockMvc.perform(get("/orders/{id}", missingOrderId))
    .andExpect(status().isNotFound())
    .andExpect(content().contentTypeCompatibleWith(
        "application/problem+json"))
    .andExpect(jsonPath("$.status").value(404))
    .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));

mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(validCreateOrderJson))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"));

mockMvc.perform(delete("/sessions/{id}", sessionId))
    .andExpect(status().isNoContent())
    .andExpect(content().string(""));
```

Assertions use matchers from Spring Test and Hamcrest; syntax may vary slightly by library version. In Spring, `content().contentTypeCompatibleWith(MediaType.valueOf("application/problem+json"))` is explicit when a string overload is unavailable in a setup.

### Testing Against Fake HTTP 200 Masking

A test suite should deliberately trigger business errors, validation errors, and system errors, then assert:

- **Exact HTTP status**, never 200.
- Body carries `type/title/status/code` per contract.
- Errors never write unintended data.
- Metrics/traces categorize responses by **actual HTTP status**.

Add integration/contract tests using real HTTP clients and proxies/gateways where needed, because controller-only tests do not verify Spring Security, reverse proxies, caching, and load balancers.

## 18. Observability: Why Returning 200 for Errors Breaks SLIs

Suppose out of 10,000 requests, 500 fail due to internal bugs, yet the app returns `200 {"success":false}` for all of them.

A dashboard tracking `2xx/5xx` classes records:

| Metric | When Wrongly Returning 200 | When Rightly Returning 500 |
|---|---:|---:|
| Total requests | 10,000 | 10,000 |
| Requests with HTTP 5xx | 0 | 500 |
| Observed 5xx error rate | 0% | 5% |
| System picture via 5xx metrics | Looks healthy | Surfaces server failures |

Numbers are **illustrative examples**. Turning errors into 200 distorts alerts, success rates, burn rates, and error budgets **whenever** telemetry uses HTTP status as its signal. That does not mean every 4xx counts as a server availability failure.

### Sensible SLI Classification

- `5xx` errors usually reflect **server failure to fulfill requests**, impacting SLOs.
- `4xx` usually reflect bad requests, missing permissions, conflicts, or quotas; may be excluded from server availability while still tracked by app error codes to catch UX or client bugs.
- A spike in `404` can mean clients call bad URLs or a release broke routes; never ignore it completely.
- `429` can reflect intentional protection or inadequate capacity/quotas.
- `202` does not prove **business job completion**; track `SUCCEEDED/FAILED` job rates separately.
- A `GET 200` returning a resource with `FAILED` status is not an HTTP error, yet may warrant a **business quality metric**.

Maintain at least two measurement layers:

1. **HTTP SLIs**: request rate, latency, status families, 5xx, timeouts, retries, saturation.
2. **Business SLIs**: orders created, declined payments, completed jobs, fixable business errors, real failure rates.

Both layers complement each other; never use a `success` envelope to replace HTTP status codes and standard telemetry.

## 19. Security and Errors: Inform Clients Without Leaking Secrets

- Omit raw credential/token details from `401/403`; `WWW-Authenticate` follows scheme syntax and may report token errors within safe protocol bounds.
- For sensitive resources, return `404` instead of `403` to conceal existence while still genuinely blocking access.
- Avoid letting clients deduce whether an ID exists via overly detailed error differences when policy requires hiding existence.
- Never return SQL, internal paths, hostnames, stack traces, secrets, or cross-tenant data in `5xx`.
- Logs include trace IDs and normalized error codes; govern PII, retention, and log access rights.
- On mutating browser-accessible endpoints, verify CSRF where auth method requires it; authentication and authorization do not appear automatically just by using `POST`.
- `405` with `Allow` advertises protocol-supported methods on a resource; never use it instead of per-user permission checks.
- Separate quota rejections (`429`) from permission denials (`403`), as clients handle them differently.

A good error schema gives clients enough detail to **correct valid behavior** while withholding unnecessary details attackers could exploit.

## 20. Anti-Patterns and Fixes

| Anti-Pattern | Harm | Fix |
|---|---|---|
| All responses `200` with JSON `success` | Monitoring, caching, retries, and clients misbehave | Return real status; Problem Details error schema |
| All exceptions mapped to `400` | Masks server bugs and dependency outages | Classify errors by root cause/mechanism |
| Empty collection search -> `404` | Clients handle valid empty queries as "errors" | `200` with empty list |
| Missing single GET resource -> `200` with `data:null` | Blurs presence vs. absence of resource | `404` per contract |
| POST created resource still always `200` | Clients miss creation signal and Location | `201 Created` when resource is created |
| Returning `202` and claiming "completed" | Clients misunderstand background tasks | Dedicated job status resource for tracking |
| Returning `204` with JSON | Violates 204 bodyless semantics | Send no body; use 200 if body needed |
| Stale PATCH version returns `500` | Clients do not know to refresh | `412` when `If-Match` fails |
| Arbitrary `401/403/404` | Broken auth flows and data leaks | Clear permission and concealment policy |
| Rate limit returns `200` or `500` | Broken retries/alerts | `429` and Retry-After policy when needed |
| Failing to separate 503 from 500 | Hard to coordinate retries and maintenance | Pick code matching infrastructure state |
| Exposing raw exception messages | Leaks infra internals/PII | Generic detail + trace ID + secure logs |
| Omitting statuses from OpenAPI | Ambiguous client codegen and tests | List responses and schemas per status |
| Testing only `200` happy paths | Protocol bugs go undetected | Full `2xx/3xx/4xx/5xx` test matrix |

## 21. Case Study: Redesigning an "All-200" Orders API

A legacy REST API returns these responses:

```http
# Lookup missing order
HTTP/1.1 200 OK
{"success":false,"code":"ORDER_NOT_FOUND"}

# Place order out of stock
HTTP/1.1 200 OK
{"success":false,"code":"INSUFFICIENT_STOCK"}

# Payment queued for processing
HTTP/1.1 200 OK
{"success":true,"message":"Payment succeeded"}

# Database error
HTTP/1.1 200 OK
{"success":false,"code":"DB_ERROR"}
```

### Contract Redesign

| Scenario | Recommended Status | Required Body/Headers |
|---|---|---|
| `GET /orders/999` not found | `404` | Problem Details, `code=ORDER_NOT_FOUND` |
| `POST /orders` out of stock or unable to reserve | `409` for inventory state conflict; possibly `422` if request data unprocessable per contract | `code=INSUFFICIENT_STOCK`, safe info for client handling |
| `POST /payments` only queued | `202` | `Location` of payment job or status tracker; never claim payment succeeded |
| `POST /orders` created successfully | `201` | `Location` URI of new order, JSON representation if needed |
| Database failure prevents handling | `503` if service truly temporarily unavailable, or `500` for unexpected fault | Problem Details without internals; telemetry/trace ID |
| `GET /orders?status=PAID` empty | `200` | `{"items":[]}` |
| `GET /payments/p-123` for failed payment | `200` | Resource `{"status":"FAILED"}`; do not turn successful read into 5xx |
| Client resends processed `POST /payments` | Per idempotency contract | Same key/request creates no new transaction; consistent response |

### Safe Migration Process

1. **Audit current clients**: find where clients rely solely on `success`, rely solely on status, or integrate through proxies/caches.
2. **Design new contract**: define status mapping table, Problem Details, stable `code`, headers, and retry policies.
3. **Document changes**: update OpenAPI, HTTP examples, and client SDKs; identify legacy clients unable to handle 4xx/5xx errors.
4. **Release with compatibility plan**: if breaking for active clients, use approved versioning/cutover or client upgrade roadmap instead of silently breaking apps.
5. **End-to-end testing**: verify status/body/headers, circuit breakers, retries/idempotency, and client error UI.
6. **Monitor post-rollout**: watch 4xx/5xx rates, `code` counts, duplicate transactions, unhandled client exceptions, and business success rates.
7. **Retire old wrong envelope** once clients migrate, avoiding maintaining two inconsistent semantics permanently.

**Note:** non-REST HTTP application protocols, such as GraphQL over HTTP or legacy RPC systems with distinct conventions, may map HTTP statuses differently. Do not mechanically apply REST tables to every protocol; this lesson focuses on **resource-oriented REST APIs**.

## 22. Practice Exercises and Critical Thinking

### Exercise A — Pick the Status

For each case, pick the HTTP code, explain why, and state minimal body/headers:

1. Client `GET /products?category=unknown`, products collection exists yet zero items match.
2. Client `GET /products/id-999`, ID does not exist.
3. Client `POST /orders` succeeds, server assigns a new ID.
4. Client `POST /exports` and job takes 10 minutes.
5. Client `PATCH /orders/123` with `If-Match` v1 while server is at v2.
6. Logged-in user calls an admin API without permission.
7. Client omits access token on an authenticated resource.
8. Client sends a request with malformed JSON syntax.
9. Client sends syntactically valid JSON with `quantity=-3`.
10. Client exceeds 100 requests/minute and should wait 30 seconds.
11. Gateway times out calling upstream.
12. `GET /jobs/job-7` succeeds and the job has `status=FAILED`.
13. `GET` with `If-None-Match` matching current ETag.
14. `DELETE /sessions/s-10` succeeds with no representation returned.

**Suggested Answers:** (1) 200 with empty collection; (2) 404; (3) 201 + Location; (4) 202 + job tracking; (5) 412; (6) 403, or 404 if hiding resource; (7) 401 + WWW-Authenticate; (8) 400; (9) 422 or 400 per convention; (10) 429 + Retry-After: 30; (11) 504 when truly a gateway timeout; (12) 200 with job status; (13) 304 no body; (14) 204 no body.

### Exercise B — Fix the Anti-Pattern Code

Old code:

```java
@PostMapping("/orders")
public ResponseEntity<ApiResult> create(@RequestBody CreateOrderRequest req) {
    try {
        Order o = orderService.create(req);
        return ResponseEntity.ok(new ApiResult(true, o, null));
    } catch (OutOfStockException ex) {
        return ResponseEntity.ok(
                new ApiResult(false, null, "INSUFFICIENT_STOCK"));
    } catch (Exception ex) {
        return ResponseEntity.ok(
                new ApiResult(false, null, ex.getMessage()));
    }
}
```

Refactor so that:

- Successful creation returns `201` and `Location`.
- Insufficient stock returns `409` or `422` per semantics/contract with Problem Details holding a stable code.
- Unexpected errors return `500` or source-appropriate status, never leaking arbitrary `ex.getMessage()`.
- Centralized exception handling and proper logging/tracing exist.
- Write at least one test proving out-of-stock **no longer returns HTTP 200** and creates no order.

### Exercise C — Design a Response Contract

Build a table with **method + URI + success case + failure case + status + body + headers** for these flows:

- Login/authentication and fetching profile.
- Creating an order with idempotency key.
- Updating shipping address with optimistic concurrency.
- Creating a refund request that may run in the background.
- Querying paginated and filtered order lists.
- Downloading a large file with Range requests.
- Per-tenant rate limiting and handling temporary outages.

Then document the responses in OpenAPI, write contract tests, and define metrics. Passing is not measured by using as many codes as possible, but by **each status accurately matching semantics and remaining consistent across similar requests**.

## 23. Pre-Release API Checklist

- [ ] Every endpoint lists success/failure statuses grounded in resource and actual behavior.
- [ ] No catch-all handler returns `200` for exceptions or `success:false`.
- [ ] `200` used for HTTP successes; empty collections are valid results, distinct from missing resources.
- [ ] `201` used only once resources are created; `Location` set when appropriate.
- [ ] `202` for unfinished work with tracking; does not promise business completion.
- [ ] `204` and `304` have no response bodies; `206` used only for partial representations per Range semantics.
- [ ] `400`, `415`, and `422` separate syntax/media type/content per contract.
- [ ] `401`, `403`, and `404` obey authentication, authorization, and resource-hiding policies.
- [ ] `405` carries appropriate `Allow`; `409` is separated from `412`/`428`.
- [ ] `429` and `503` convey quota/overload policies with `Retry-After` when appropriate.
- [ ] `5xx` leaks no infrastructure internals, includes trace IDs for investigation.
- [ ] Error bodies use Problem Details or structured schemas consistent with actual HTTP status.
- [ ] Cache policies and conditional requests never store/serve sensitive data improperly.
- [ ] Retry policies account for idempotency and side effects, especially payment/order POSTs.
- [ ] OpenAPI lists actual response statuses, headers, media types, and schemas.
- [ ] Tests cover happy paths, validation, auth, conflicts, not found, rate limits, and server errors.
- [ ] HTTP metrics and business metrics are separated to surface real failures.

## 24. Core Takeaways

**Status codes are the shared language between REST APIs and the HTTP ecosystem.** Return `200` only when the request **succeeded per contract**; use `201` for resource creation, `202` for accepted unfinished work, `204` for bodyless success, `304` for conditional caching, and `4xx/5xx` to convey the exact error category.

**Never use `HTTP 200 + error object` to hide failures**, yet also never turn every unfavorable business state into an HTTP error. Reading a resource with `status=FAILED` is a successful read; a rejected creation/mutation request needs an error status.

When designing, establish **what the client asked for, what the server finished, and what the client must do next**. Then maintain consistency across **status, body, headers, cache/retry policies, OpenAPI, and Java/Spring tests**. That is the foundation for APIs that are easy to integrate, operate, and trust.
