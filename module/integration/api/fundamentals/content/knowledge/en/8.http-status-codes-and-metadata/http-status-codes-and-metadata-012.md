# Keeping Status Code, Headers, and Body Meaning Consistent

An HTTP response is not just JSON. When two systems integrate over an API, the **status code**, **response headers**, and **response body** together form a machine-readable and machine-processable contract. If these three layers contradict each other, the consumer has to guess what happened; the consequences can be wrong retries, duplicate writes, ignored errors, or corrupted business states.

For instance, the following response creates ambiguity:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "error": "ORDER_NOT_FOUND"
}
~~~

HTTP states the request succeeded, while the body states the order was not found. A library checking for 2xx status, a gateway logging success metrics, and a client inspecting `success` may reach **three different conclusions**. The problem is not that the body carries a `success` field, but that **outcome definitions at the HTTP layer and application layer disagree**.

In the **HTTP Status Codes and Response Metadata** section, this lesson helps you design a unified rule: given **the request, HTTP method, and business outcome**, determine the exact status, required headers, and matching body. Examples use orders, payments, and report-export APIs, accounting for security, performance, reliability, and cross-system compatibility.

## 1. Three response layers serving three distinct purposes

~~~mermaid
flowchart TD
    A["Request processing outcome"] --> B["HTTP status code<br/>Communication outcome class"]
    A --> C["Response headers<br/>Metadata and handling directives"]
    A --> D["Response body<br/>Resource or error representation"]
    B --> E["Client interprets per contract"]
    C --> E
    D --> E
~~~

| Layer | Question it answers | Example |
| --- | --- | --- |
| **Status code** | Did the request succeed, get accepted, need another step, or hit what kind of error? | `200`, `201`, `202`, `404`, `409`, `503` |
| **Headers** | What is the data format, resource location, representation version, caching, auth, or retry timing? | `Content-Type`, `Location`, `ETag`, `Cache-Control`, `WWW-Authenticate`, `Retry-After` |
| **Body** | What does the resource look like? If an error, what is the business code, failing field, and remediation? | Order JSON, `application/problem+json` |

The three layers complement each other; none replaces the others. With `201 Created`, `Location` can give the client the newly created resource's address while the body carries the order representation. With `401 Unauthorized`, `WWW-Authenticate` carries the auth challenge while the body provides a clear error. With `204 No Content`, **there is no body to decode**.

### From an integrating client's perspective

Clients should process responses in a clear sequence:

1. Determine whether a **complete HTTP response was received** or only a network-level timeout/reset occurred.
2. Read the **status code** to identify success, redirection, client error, or server error branches.
3. Read **headers meaningful for that status**, such as `Location`, `ETag`, or `Retry-After`.
4. **Decode the body only when permitted and actually present**, based on `Content-Type` and the published schema.
5. Interpret business error codes, resource states, and retry/reconciliation rules.

Never call `response.json()` unconditionally on every outcome, because `204`, `304`, and `HEAD` responses have no response body to parse.

## 2. Consistency rule table for common scenarios

| Scenario | Status | Key headers | Reasonable body |
| --- | --- | --- | --- |
| Read one order successfully | `200 OK` | `Content-Type: application/json`, optionally `ETag` | Order representation |
| Read collection with zero items | `200 OK` | `Content-Type: application/json` | Collection with `data: []` |
| Resource creation completed | `201 Created` | `Location` when new URI exists; `Content-Type` if body present | New resource representation or fitting metadata |
| Task accepted for later execution | `202 Accepted` | Optionally `Location` pointing to tracking resource | ID and status like `queued` |
| Succeeded, returning no body | `204 No Content` | Optionally `ETag` when appropriate | **No body** |
| Metadata check request | `200 OK` for `HEAD` | Same headers as corresponding `GET`, per HEAD rules | **No body** |
| Cached representation still valid | `304 Not Modified` | Cache/validator-related headers | **No body** |
| Malformed JSON request syntax | `400 Bad Request` | `Content-Type: application/problem+json` | Error description |
| Missing or invalid authentication | `401 Unauthorized` | **`WWW-Authenticate`** | Error description, no secrets leaked |
| Method disallowed on resource | `405 Method Not Allowed` | **`Allow`** | Optional error description |
| Business state conflict | `409 Conflict` | `Content-Type: application/problem+json` | Stable error code, conflicting state |
| `If-Match` condition failed | `412 Precondition Failed` | Optionally metadata valid for reconciliation | Failed precondition description |
| Rate limit exceeded | `429 Too Many Requests` | `Retry-After` if wait time known | Rate-limit error code |
| Upstream timed out at gateway | `504 Gateway Timeout` | Correlation metadata if available | Gateway error if response can still be formed |

“Key headers” are not a mandatory list for every scenario. A `201` response need not always carry a body; `202` does not automatically guarantee a job resource; `ETag` and cache headers depend on API support. The contract must state **its specific choices**.

### Consistency does not mean forcing the same JSON wrapper on every status

Some teams try to force every response into:

~~~json
{
  "success": true,
  "data": {},
  "error": null
}
~~~

Envelope wrappers can help on content-bearing responses, yet must never be used to violate HTTP. For example:

- `204 No Content` must not return `{"success":true}` in a body.
- `304 Not Modified` must not return `{"unchanged":true}` in a body.
- `HEAD` returns no body even when the matching `GET` returns JSON.
- Error responses should use a dedicated error schema instead of forcing clients to inspect inner flags inside a `200`.

Use **status to classify the outcome**, **headers to direct handling**, and **body to supply necessary detail**.

## 3. Class 2xx: distinguishing completed, created, and accepted

### 3.1. `200 OK`: HTTP operation succeeded, representation optional

When reading an order:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-8"
Cache-Control: private, no-store

{
  "id": "ord_517",
  "status": "confirmed",
  "customerId": "cus_104",
  "currency": "VND",
  "totalAmountMinor": 350000
}
~~~

Three consistent layers: status indicates a successful read; `Content-Type` confirms the body is JSON; body is the **order representation**, not a disguised error message. `Cache-Control` here restricts caching due to private data. `ETag` supplies a representation validator if the API supports conditional updates; returning ETag does not by itself authorize shared caching.

If `GET /v1/orders?status=confirmed` yields no items, the response can be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [],
  "page": {
    "limit": 20,
    "nextCursor": null
  }
}
~~~

**An empty collection does not mean the collection URI does not exist.** `200` with an empty array usually expresses this more accurately than `404`, unless the collection/path itself truly does not exist under the contract.

### 3.2. `201 Created`: new resource created

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "draft",
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

`201` confirms one or more resources were created by the request. `Location`, when provided, identifies the primary created resource; the URI may be relative or absolute per HTTP rules and API design. The body illustrates the new resource.

Common contract bugs:

- Returning `201` when work was only queued and the claimed resource has not yet been created.
- Returning `Location` pointing to an internal backend hostname/path unreachable by partners.
- Returning an ID in the body that differs from the ID in `Location`.
- Returning `201` while the body declares `error: "CREATE_FAILED"`.

If the client needs to revisit the resource, supply a public, stable URI consistent with the body's identity.

### 3.3. `202 Accepted`: request accepted, no commitment to final outcome

Large report exports typically cannot complete within a brief HTTP request:

~~~http
POST /v1/export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reportType": "orders",
  "month": "2026-11"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/export-jobs/job_901

{
  "id": "job_901",
  "status": "queued",
  "links": {
    "self": "/v1/export-jobs/job_901"
  }
}
~~~

`202` means the request **was accepted for processing**, with no guarantee that processing will succeed or even finish. Body `status: queued` aligns with that. `Location` pointing to the tracking resource here is an **API convention**, not a mandatory requirement on `202` in every system.

Later, the client checks:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "completed",
  "resultUrl": "/v1/export-jobs/job_901/result"
}
~~~

**Separate the two status layers:** `200 OK` confirms the **job status read** succeeded; `status: completed` shows the **business work** finished. There is no contradiction because the two layers answer two different questions. If the job failed, `GET` can still return `200` with `status: failed` and a task error code, since reading the job resource succeeded. Never return `500` every time a previously failed job is queried.

### 3.4. `204 No Content`: succeeded without a body

Note update example:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote": "Deliver after 5 PM"
}
~~~

~~~http
HTTP/1.1 204 No Content
ETag: "order-9"
~~~

`204` states the request succeeded and the server returns no message content. `ETag` can inform the client of the new validator per contract. **Never send a JSON body and never send `Content-Length` in a `204` response.**

Wrong:

~~~http
HTTP/1.1 204 No Content
Content-Type: application/json

{"success": true}
~~~

This is a protocol contradiction. Some clients drop the body, while parsers or proxies may misbehave; the body itself is forbidden.

### 3.5. `205 Reset Content` and `206 Partial Content`

These two codes are rarer in standard JSON APIs, yet clearly illustrate how status governs the body:

- **`205 Reset Content`**: asks the user agent to reset its input view; the response must contain no content. Use only when these exact semantics apply.
- **`206 Partial Content`**: successful response for a partial representation per a Range request; requires range metadata and fitting content type, such as `Content-Range` for a single range.

Partial file download example:

~~~http
GET /v1/reports/report_12/download HTTP/1.1
Range: bytes=0-99
~~~

~~~http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Range: bytes 0-99/1000
Content-Length: 100

[first 100 bytes of file content]
~~~

`206` must not be used to mean “returning 20 items out of 1,000 orders” when an API paginates via query parameters and JSON; paged list responses are normally `200 OK` with pagination metadata. `206` belongs to HTTP Range partial content.

## 4. `3xx` and `304`: statuses that do not always carry a JSON body

### Redirects with `Location`

Some APIs use redirects to point to data sources or task results:

~~~http
HTTP/1.1 303 See Other
Location: /v1/export-jobs/job_901/result
~~~

`303 See Other` directs the client to view another resource using a retrieval request, typically GET after POST. Meanwhile, `307 Temporary Redirect` and `308 Permanent Redirect` preserve the method when clients follow redirects per protocol semantics. Auto-redirect behavior depends on libraries, security policies, and body replayability.

Considerations:

- Never forward tokens and bodies to untrusted hosts.
- Never use redirects as a substitute for write-operation idempotency.
- If the API expects clients to follow redirects, document the status code and `Location`.
- Never let gateways generate `Location` pointing to unreachable internal addresses.

### `304 Not Modified`: stored representation remains usable

A client holding a stored representation and validator `ETag: "order-8"` can send:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "order-8"
~~~

If the condition holds under conditional GET semantics:

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-8"
Cache-Control: private, max-age=30
~~~

`304` **has no response body**; it supplies metadata enabling the client/cache to reuse its stored representation rather than transferring a new one. Therefore:

- The client **must not** call a JSON parser on a `304` body.
- The client must hold a matching stored representation to benefit from `304`.
- `ETag` identifies the representation validator per server rules, not an independent business ID.
- Cache headers must align with sensitive data and permissions; `private` prohibits shared caches from storing the response.
- `304` is not equivalent to `204`: one says a stored representation remains valid, while the other says an operation succeeded with no content.

Never assume every `GET` is cacheable. An API can restrict or forbid storage using appropriate `Cache-Control`. Without published conditional-request support, clients must not assume `If-None-Match` always works as hoped.

### `HEAD` also has no body

`HEAD /v1/orders/ord_517` may receive `200 OK` and headers describing the matching representation, yet **no response content**. `Content-Length`, if sent on HEAD, describes the content length a corresponding GET would transfer under matching conditions—not bytes of the HEAD body itself. Never treat an “empty body” as proof that the resource holds no data.

## 5. 4xx error codes: status and metadata must point clients to the fix

4xx codes indicate an issue linked to the request or access conditions. Classify them so clients know whether to fix data, re-authenticate, check permissions, or resolve conflicts.

| Scenario | Usually appropriate status | Metadata to watch | What should the client do? |
| --- | --- | --- | --- |
| Malformed JSON syntax | `400 Bad Request` | `Content-Type: application/problem+json` if error body present | Fix request |
| Missing/invalid token | `401 Unauthorized` | **`WWW-Authenticate`** per auth scheme | Re-authenticate |
| Authenticated caller lacks permission | `403 Forbidden` | Non-disclosure data policy | Stop or request permission |
| Resource not found | `404 Not Found` | Stable error body if published | Check ID or existence |
| Method disallowed | `405 Method Not Allowed` | **`Allow`** | Pick a supported method |
| Client rejects response types server offers | `406 Not Acceptable` | `Accept` negotiation details | Adjust `Accept` or pick supported format |
| Request sends unsupported body format | `415 Unsupported Media Type` | Relates to request `Content-Type` | Fix Content-Type or sent format |
| Resource state conflict | `409 Conflict` | Business error code | Re-read, resolve conflict |
| `If-Match` precondition failed | `412 Precondition Failed` | ETag/precondition per contract | Fetch new representation and resolve contention |
| Syntactically valid content fails rules | `422 Unprocessable Content` | Field error list if appropriate | Fix business data |
| Too many requests | `429 Too Many Requests` | `Retry-After` if present | Throttle, wait reasonably |

An API may choose `400` for many validation errors instead of `422`. What matters is **defining clear criteria and enforcing them consistently**, rather than insisting on one status in every situation.

### `401` and `WWW-Authenticate`

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTH_REQUIRED"
}
~~~

A `401` response must carry at least one `WWW-Authenticate` challenge applicable to the target resource per HTTP. This header is **authentication-control metadata** and cannot be replaced by `{"loginRequired":true}` in the body.

If the caller has a valid token yet cannot view another organization's order, `403` or existence-hiding `404` may apply per policy. Never return `401` merely because an authorization check failed when authentication is valid.

### `405` and `Allow`

~~~http
PUT /v1/orders/ord_517 HTTP/1.1
Content-Type: application/json

{"status": "shipped"}
~~~

If the API does not support PUT on orders:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/method-not-allowed",
  "title": "Method not allowed",
  "status": 405,
  "code": "METHOD_NOT_ALLOWED"
}
~~~

`Allow` is **mandatory** in a `405` response, listing the methods currently supported by the target resource. The list in this example is accurate only if those methods are genuinely implemented. Never advertise `Allow: DELETE` when the resource cannot be deleted per contract.

### `409` differs from `412`

Suppose an order can only be cancelled while in `draft`. If a caller tries cancelling a delivered order, the business conflict can be `409 Conflict`:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_CANNOT_BE_CANCELLED",
  "detail": "The order has already completed delivery and cannot be cancelled."
}
~~~

Another case: caller updates with `If-Match: "order-8"` while the current representation has a new ETag. When the precondition fails, `412 Precondition Failed` is appropriate:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/precondition-failed",
  "title": "Precondition failed",
  "status": 412,
  "code": "RESOURCE_VERSION_MISMATCH"
}
~~~

`409` expresses a resource/business conflict; `412` reflects that **the submitted HTTP precondition failed**. Never return `200` with `{"error":"VERSION_MISMATCH"}` in either scenario.

### `415` differs from `406`

- `415 Unsupported Media Type`: server cannot process the **request body format**, e.g. client sends XML to a JSON-only endpoint.
- `406 Not Acceptable`: server has no response representation matching the **client's `Accept` header**, when the server chooses rejection over fulfillment.

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/xml
Accept: application/json

<order>...</order>
~~~

If the endpoint accepts only JSON, the server can return `415` with a structured error. Conversely, a valid request specifying `Accept: application/xml` on a JSON-only API can trigger `406` under content negotiation policy.

The contract must keep clear that `Content-Type` is the **format of the body being sent**, while `Accept` is the **response format the client wants**; never confuse the two.

## 6. 5xx error codes and network faults: preserve business outcome boundaries

Class 5xx indicates a server/gateway failed to fulfill the request as expected. Yet not all failures permit concluding the business operation did not occur.

| Scenario | Common code | Key implication |
| --- | --- | --- |
| App hit unexpected error | `500 Internal Server Error` | Server failed to fulfill request at protocol layer |
| Gateway received invalid upstream response or connect fault per implementation | `502 Bad Gateway` | Communication issue through intermediary |
| Service temporarily unavailable/overloaded | `503 Service Unavailable` | May support waiting and retrying |
| Gateway did not receive timely upstream response | `504 Gateway Timeout` | Upstream may still be executing |
| Client timeout/reset before HTTP response | **No HTTP status code** | Transport state/write side effects need reconciliation |

### `503` and `Retry-After`

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_OVERLOADED"
}
~~~

`Retry-After: 30` advises waiting **30 seconds** before sending the next request per header semantics. This header may also be an HTTP-date. Not every `503` or `429` includes `Retry-After`, and it **does not guarantee the retry will succeed**.

Clients must combine `Retry-After` with retry limits, backoff/jitter, deadlines, and business safety. For write-side-effecting `POST`s, check idempotency/reconciliation before resending.

### `504` after backend already committed

~~~mermaid
sequenceDiagram
    participant C as Sales client
    participant G as Gateway
    participant O as Orders API
    participant D as Database
    C->>G: POST /orders + Idempotency-Key
    G->>O: Forward request
    O->>D: Write order ord_517
    D-->>O: COMMIT succeeded
    Note over G: Upstream timeout expired
    G-->>C: 504 Gateway Timeout
    O--xG: 201 response arrived too late
    C->>G: Reconcile GET or retry with same key
    G-->>C: Determine outcome of order intent
~~~

`504` returned by a gateway **does not prove Orders API did not create the order**. If the client resends POST with a different idempotency key, two orders may be created. Integration contracts should publish lookup mechanisms by request ID, idempotency key, or operation resource.

### Never synthesize JSON errors when no HTTP response arrived

DNS errors, TLS handshakes, connection resets, or client-side timeouts can occur **before any status line is received**. Clients must never default `status = 500` or read `response.body.code` when no response exists. Keep transport failures separate from HTTP errors for proper retry and alerting logic.

## 7. Structured error bodies must match status, never mask it

One standardized way to describe HTTP errors is `application/problem+json`. Validation failure example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req_72c

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Validation failed",
  "status": 422,
  "detail": "Some fields are invalid.",
  "instance": "/v1/orders",
  "code": "VALIDATION_ERROR",
  "requestId": "req_72c",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

Key members:

| Member | Meaning |
| --- | --- |
| `type` | URI identifying the **problem type**, optionally linking to docs; illustrative address in example |
| `title` | Stable, readable summary of the problem type |
| `status` | HTTP code for in-body reference; **must match the on-wire HTTP status if included** |
| `detail` | Specific explanation for this occurrence, may change or localize |
| `instance` | Identifier for this problem occurrence; usage defined by contract |
| `code` | Extension field, stable code for programmatic handling |
| `requestId` | Extension field for log correlation, if provided by API |
| `violations` | Extension field for per-field errors, if needed |

`type`, `title`, `status`, `detail`, and `instance` carry semantics in Problem Details; fields like `code`, `requestId`, and `violations` are **not required by the base specification** and are API-defined. On an actual error response, the on-wire HTTP status is the primary classifier; the body's `status` field must never be used to patch over a wrong HTTP status.

### Never use `detail` as an error code

Both messages below carry the exact same business code:

~~~json
{"code":"ORDER_STATE_CONFLICT","detail":"Đơn không còn ở trạng thái draft."}
~~~

~~~json
{"code":"ORDER_STATE_CONFLICT","detail":"The order is no longer in draft status."}
~~~

If a client branches by matching `detail`, localization or copy edits break the integration. Branch on **HTTP status + stable `code`**, reserving `detail` for display or troubleshooting.

### Error bodies must not leak sensitive data

Never return stack traces, SQL statements, tokens, credentials, other tenants' data, or unnecessary internal details. `requestId` lets operators locate logs securely without leaking database details externally. For `404` responses hiding resource existence, ensure the body reveals neither owner names nor resource details.

## 8. Content-Type, Content-Encoding, and Vary must reflect the true representation

**`Content-Type` describes the format of the body being sent**, not every type the server knows how to handle. Examples:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord_517","status":"confirmed"}
~~~

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"

[PDF bytes]
~~~

If an API returns a PDF document while declaring `Content-Type: application/json`, clients/SDKs may misparse, download improperly, or misrender in browsers. If the body is compressed, `Content-Encoding` must describe the transformation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip-compressed JSON bytes]
~~~

`Content-Type` remains the media type of the decoded data; `Content-Encoding` describes the content coding applied during transfer. `Vary` informs shared caches which request headers influence representation selection. Never emit `Content-Encoding: gzip` if the body is not actually gzip-compressed.

### Localization and `Vary: Accept-Language`

If response content varies by `Accept-Language`, the server can declare `Content-Language` and `Vary: Accept-Language` as needed. If a shared cache ignores language variants, users may receive descriptions in another user's language.

For JSON APIs, localizing the `detail` error field is acceptable, yet **error codes and state meanings must never change across languages**.

### Content-Length is not JSON character count

`Content-Length`, when used, measures **content bytes on the wire per applicable framing**, not Unicode character count. JSON containing Vietnamese text can have more UTF-8 bytes than characters. Let the HTTP library compute this header; never count characters and write it manually.

Do not send `Content-Length` on `204 No Content`. `HEAD` and `304` follow specialized rules regarding declaring the length **of the corresponding representation**, so never apply a blanket rule “all bodyless responses have `Content-Length: 0`”.

## 9. ETag, HTTP preconditions, and update consistency

`ETag` is a validator for the **selected representation**. It helps clients avoid overwrites and cut reload traffic. However, the contract must align ETag, method, precondition, and status.

### Conditional update flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    C->>A: GET /orders/ord_517
    A-->>C: 200 + ETag: "order-8" + JSON
    C->>A: PATCH + If-Match: "order-8"
    alt ETag still matches
        A-->>C: 204 No Content + ETag: "order-9"
    else ETag mismatch
        A-->>C: 412 Precondition Failed
    end
~~~

Meaning:

- `GET` returns a validator for the current representation.
- `If-Match` instructs the server to apply the request **only if the precondition holds** per protocol rules.
- If the validator changed and the precondition fails, `412` reports the update was blocked.
- On success, the server may supply a new `ETag`, including on `204` when HTTP conditions are met.

Never use `304` instead of `412` on updates. `304` belongs to conditional retrieval when the client already holds a matching cached representation; `412` belongs to a failed precondition. `If-Match` uses **strong comparison** per HTTP, so weak ETags cannot act as strong validators here.

### ETag is not a resource ID

An order keeps ID `ord_517` for its entire lifetime, while ETag changes whenever its representation changes. Never treat `ETag: "order-8"` as a permanent order ID, and never assume every updated field mutates the ETag in a predictable pattern.

### Never report success when an update was rejected

Wrong:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"updated":false,"reason":"VERSION_MISMATCH"}
~~~

If the API confirms the edit **was not applied because `If-Match` failed**, `412` is clearer and more interoperable. Business conflicts without `If-Match` fit `409`. Status-driven clients can then act cleanly without inspecting custom booleans.

## 10. Cache-Control and response privacy

`200` alone does not mean data is safe to cache. Cache headers must match data freshness guarantees and permissions.

| Data | Policy to consider | Why |
| --- | --- | --- |
| Rarely changing public product catalog | `Cache-Control: public, max-age=60` if suitable | CDN/shared caches reduce load |
| Orders containing customer info | `Cache-Control: private` or `no-store` per requirements | Prevents shared caches serving data across users |
| Tokens, recovery codes, highly sensitive data | `Cache-Control: no-store` | Must not be stored in caches |
| Payment state needing fresh reconciliation | Suitable freshness policy and potentially `no-store` | Avoids stale statuses driving wrong decisions |
| Unchanged response with ETag | `304` with matching validator and required metadata | Reuses existing representation without resending body |

`private` and `no-store` mean different things: `private` restricts shared caches, while `no-store` forbids storage per caching rules. Never use `private` as an authentication mechanism; recipients must still validate tokens and resource permissions.

### Never enable caching solely for low latency

Caching speeds up APIs yet breaks business correctness if clients need immediate post-write visibility. Define freshness bounds, invalidation strategies, complete cache keys covering query/header variants, and per-user/tenant isolation. When `Vary` is present, caches must honor the specified headers.

A cached response can still be `200 OK` even though the backend never handled that call. During incident triage, combine client, gateway/CDN, and backend logs.

## 11. Retry-After, Location, Allow, and WWW-Authenticate: action-driving headers

These four headers demonstrate why metadata is never optional decoration:

| Header | Accompanies | Practical directive |
| --- | --- | --- |
| `Location` | `201`, `3xx`, and other contract-defined cases | URI of new resource or redirect destination |
| `Retry-After` | Common on `429`, `503`; distinct semantics on certain redirects | Suggested wait duration/timestamp before next action |
| `Allow` | **Mandatory on `405`** | Set of supported methods for the target resource |
| `WWW-Authenticate` | **Mandatory on `401`** | Required authentication challenge |

### Contradictions to avoid

- `201` + `Location: /orders/ord_517`, while body carries `id: "ord_518"`.
- `303 See Other` missing the `Location` needed for the client to know the target.
- `405` missing `Allow`, or `Allow` listing methods not actually permitted.
- `401` missing `WWW-Authenticate` and returning errors only in JSON.
- `429` + `Retry-After: 60` while body tells clients to retry immediately, with no clear precedence.
- `204` carrying `Content-Type: application/json` and a JSON body.
- `200` with a new ETag, while `304` for that validator carries conflicting cache metadata.

Not every status must carry every header. The contract must state **which headers are mandatory, which are optional, and how clients behave when absent**.

## 12. Three integration flows from request to consistent outcome

### Flow A — Create order, receive URI, and read back

~~~mermaid
sequenceDiagram
    participant C as Sales client
    participant O as Orders API
    C->>O: POST /orders
    O-->>C: 201 Created + Location: /orders/ord_517
    C->>O: GET /orders/ord_517
    O-->>C: 200 OK + JSON id=ord_517
~~~

Invariants to preserve:

1. `201` clearly states resource creation finished.
2. `Location`, body ID, and the resource returned by `GET` all refer to **one exact order**.
3. If an error hits after backend commit, the client uses an idempotency key or external reference to reconcile instead of creating a new intent.
4. Reading the resource enforces authorization, not merely possessing the URI.

### Flow B — Long task, separating acceptance from final outcome

~~~mermaid
sequenceDiagram
    participant C as Reporting client
    participant A as Export API
    C->>A: POST /export-jobs
    A-->>C: 202 Accepted + jobId
    loop Until terminal state
        C->>A: GET /export-jobs/job_901
        A-->>C: 200 OK + job.status=running
    end
    C->>A: GET /export-jobs/job_901
    A-->>C: 200 OK + job.status=completed
~~~

Invariants:

- `202` does not say the job finished.
- `200` on reading job status does not mean the business job succeeded.
- The body defines states `queued`, `running`, `completed`, `failed`, and how to fetch the result per contract.
- The client enforces polling bounds, timeouts, retries, and post-disconnect reconciliation.

### Flow C — Concurrent updates, cache validators, and preconditions

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant O as Orders API
    A->>O: GET order
    O-->>A: 200 + ETag "order-8"
    B->>O: PATCH order + If-Match "order-8"
    O-->>B: 204 + ETag "order-9"
    A->>O: PATCH order + If-Match "order-8"
    O-->>A: 412 Precondition Failed
    A->>O: GET to re-read
    O-->>A: 200 + ETag "order-9"
~~~

Invariants:

- A's request must not report `200` success once the precondition failed.
- A must decide how to resolve the conflict after reading the fresh version.
- The new `ETag` represents the new validator; never guess ETag string internals.
- Dedicated business rules like an order no longer permitting edits can use `409` with an application error code.

## 13. Faulty response patterns and how to fix them

| Faulty pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| `200` + `{"success":false,"error":"NOT_FOUND"}` | HTTP claims success while body claims failure | `404` with error body |
| `201` + `{"status":"queued"}` when no resource created yet | Confuses accepted with created | `202` + tracking URI/status if present |
| `204` + `{"message":"deleted"}` | `204` forbids a response body | Omit body or pick a body-bearing status |
| `304` + new resource JSON | `304` carries no body | Use `200` to deliver a fresh representation |
| `401` missing `WWW-Authenticate` | Missing required auth metadata | Add appropriate challenge |
| `405` missing `Allow` | Violates HTTP requirements for `405` | List supported methods |
| `200` + `Content-Type: application/pdf` with JSON body | Metadata mismatches actual body bytes | Send matching Content-Type or format |
| `409` + body claiming `"created":true` | Contradicts request outcome | Error code and body both describe conflict |
| `429` + body urging immediate retry while header says wait | Client doesn't know which takes priority | Establish one consistent retry policy |
| `503` + error code `INVALID_FIELD` | Confuses transient service failure with request error | Use 4xx for client errors |
| `504` + body claiming `"orderNotCreated":true` when unknown | Gateway lacks commit visibility | State outcome is uncertain; support reconciliation |
| `200` JSON containing another tenant's data with `Cache-Control: private` | Cache headers do not replace authorization | Enforce per-resource permissions, fix cache keys |

### A response with a “schema-valid body” and wrong status is still a bug

Suppose an error body satisfies every Problem Details field, yet the server still sends `HTTP/1.1 200 OK`. HTTP clients may treat the call as successful, error metrics undercount, and retry policies fail to trigger. **Validating JSON Schema alone is not enough**: contract tests must verify status line, headers, and body together.

## 14. Writing contract tests across all three layers

A solid test suite verifies **invariants across status, headers, and body**, not merely 2xx codes. An application test helper can be modeled as:

~~~python
def assert_response_contract(response, expected_status):
    assert response.status_code == expected_status

    # Statuses prohibited from carrying a response body.
    if response.status_code in (204, 205, 304):
        assert response.content == b""

    # 405 must declare supported methods.
    if response.status_code == 405:
        assert "Allow" in response.headers

    # 401 must carry an appropriate challenge.
    if response.status_code == 401:
        assert "WWW-Authenticate" in response.headers

    # When using Problem Details, body status must match.
    content_type = response.headers.get("Content-Type", "").split(";")[0]
    if content_type == "application/problem+json":
        problem = response.json()
        if "status" in problem:
            assert problem["status"] == response.status_code
~~~

This is **Python pseudocode modeled after typical HTTP client response interfaces**; adapt it to your library. It does not cover every HTTP rule (such as HEAD, framing, redirects, or extension-mandated headers), yet demonstrates multi-layer consistency assertions.

### Suggested test matrix for an orders API

| Test case | Request | Expected status | Headers/body to assert |
| --- | --- | --- | --- |
| Read valid order | `GET /orders/ord_517` | `200` | Matching JSON ID, proper Content-Type |
| Read empty collection | `GET /orders?status=unknown` | `200` if filter valid | `data: []`, no “not found” error |
| Create order | `POST /orders` | `201` | `Location`/ID/body refer to same resource |
| Queue long job | `POST /export-jobs` | `202` | `jobId` and non-terminal status |
| Update with no body | `PATCH /orders/ord_517` | `204` | Empty body; ETag if supported |
| Unchanged conditional GET | `GET` + `If-None-Match` | `304` | No body, valid validator |
| Missing token | `GET /orders/ord_517` | `401` | `WWW-Authenticate` |
| Wrong method | `PUT` on unsupported endpoint | `405` | Accurate `Allow` |
| Wrong request media type | `POST` with unsupported XML | `415` | Format error code |
| Concurrent update | `PATCH` + stale ETag | `412` | Error body with precondition code |
| Exceeded rate limit | Calls over quota | `429` | `Retry-After` if provided by policy |
| Upstream timeout post-commit | `POST` under fault injection | `504` or client timeout | Never claim work didn't happen; safe reconciliation |
| Error response generation | Business-violating request | Appropriate `4xx` | Problem `status` matches HTTP, stable `code` |

### Verifying behavior through gateways and proxies

In real integrations, a gateway can generate `401`, `429`, `502`, `503`, or `504` itself. The backend might return compliant Problem Details while the gateway serves a default HTML error page. Test **through the public API endpoint**, not only directly against handlers.

Questions to test:

- Does the gateway preserve `Content-Type`, `Location`, `ETag`, and critical headers?
- Does `201` expose a public host/URI instead of an internal host?
- Does a gateway-generated `401` include a valid `WWW-Authenticate`?
- Does a rate-limiter `429` use the proper error schema or have documented exceptions?
- When a connection drops mid-body, does the client distinguish truncated read errors from `200` success?
- Does caching honor `304`, `Vary`, and per-tenant data isolation?
- During rolling deploys, do all replicas preserve identical status/header/body semantics?

If a gateway cannot produce the exact JSON schema in every scenario, **honestly document the exceptions in the contract** and build client fallbacks for non-conforming error payloads.

## 15. Versioning and contract compatibility go beyond the body

Many teams equate backward compatibility solely with “whether JSON adds/removes fields”. Yet changing statuses or headers can break clients just as easily.

Examples:

- Changing `201 Created` to `200 OK` on resource creation breaks logic waiting for `Location`.
- Changing `202 Accepted` to `200 OK` with a `queued` body tricks clients into thinking work completed unless specified.
- Dropping `ETag` breaks `If-Match` flows.
- Switching `409` to `200` with an error body misroutes retry branching.
- Changing `Content-Type` from `application/json` to `text/plain` even with JSON-shaped bodies causes strict clients to refuse parsing.
- Removing `Retry-After` when previously promised makes throttling harder for clients.
- Changing `Location` to a new URI or host can break persisted references.
- Changing `Cache-Control` policies alters freshness and data exposure risks.

Compatibility planning must consider **existing consumers**: which statuses/headers clients rely on, what is optional, and migration paths when rules shift. OpenAPI records statuses, content types, headers, and error schemas, yet business guarantees like “`202` is not completion” still require prose docs and tests.

### OpenAPI excerpt expressing all three layers

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create order
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the newly created order
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
        '400':
          description: Invalid request
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type:
                    type: string
                  title:
                    type: string
                  status:
                    type: integer
~~~

This is an **illustrative excerpt**, omitting request bodies, security schemes, other statuses, and full error schemas. The key point is that OpenAPI documents more than JSON; it must publish **response codes and headers bound to each code**.

## 16. Decision workflow when designing a response

~~~mermaid
flowchart TD
    A["Request outcome"] --> B{"Complete HTTP response received?"}
    B -->|"No: timeout/reset"| X["Report transport error<br/>never fabricate HTTP status"]
    B -->|"Yes"| C{"Request processed successfully?"}
    C -->|"No"| D{"Caller/precondition error?"}
    D -->|"Yes"| E["Matching 4xx + required metadata<br/>+ structured error if body present"]
    D -->|"No"| F["Appropriate 5xx / gateway status<br/>+ safe correlation info"]
    C -->|"Yes"| G{"Resource creation finished?"}
    G -->|"Yes"| H["201 + Location if suitable<br/>+ resource body if sent"]
    G -->|"No"| I{"Only accepted for later processing?"}
    I -->|"Yes"| J["202 + status / tracking URI"]
    I -->|"No"| K{"Need to return representation?"}
    K -->|"Yes"| L["200 + Content-Type + schema-valid body"]
    K -->|"No"| M["204 + no body"]
~~~

This flowchart covers common cases; HTTP also includes `3xx`, `206`, `304`, `205`, and other specialized codes. Never force a status onto a business flow via a flowchart without checking method, preconditions, and contract.

**Practical workflow:**

1. Determine the **business intent** and HTTP method of the request.
2. Identify communication outcome: succeeded, accepted for processing, redirect, request error, server error, or no response.
3. Choose the **specific status** per HTTP semantics, not out of habit of always returning `200`.
4. List **required/used headers** for that status: `Location`, `ETag`, `WWW-Authenticate`, `Allow`, `Retry-After`, `Content-Type`, `Cache-Control`...
5. Specify **whether a body exists**. If yes, choose the matching success/error schema and bound sensitive data.
6. Define the **client's follow-up action**: re-read, poll job, fix request, re-authenticate, conditional retry, or reconcile.
7. Write contract tests asserting **status–header–body never contradict**.
8. Verify through API gateways, caches/proxies, and multiple backend versions before release.

## 17. Self-practice: spot the consistency bug in responses

**Scenario A.** Client calls `POST /v1/orders` and receives:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"id":"ord_517","status":"completed"}
~~~

Can we assert the order was created successfully?

**Hint:** Not from this snippet alone. `202` only says accepted for processing; `status: completed` may be a business state, yet if the server actually finished creating the order and wants to commit immediately at request time, `201` is clearer. Check the meaning of `id`, tracking resources, and contract to eliminate ambiguous “completed” states.

**Scenario B.** Client sends a successful `PATCH`, gets `204 No Content`, and hits a JSON parse error because there is no body. What is wrong?

**Hint:** The client is wrong to force JSON parsing on every response. On `204`, the body must be empty. Nor should the API stuff JSON into `204` just to appease a parser.

**Scenario C.** `GET` with `If-None-Match` returns `304`, yet the server sends a new JSON body. Should this be treated as a fresh resource version?

**Hint:** No. `304` has no body; to send a new representation, respond with a body-bearing status, typically `200`. This is a contract bug to fix.

**Scenario D.** `GET` uses an expired token; server returns `401` with body `{"code":"TOKEN_EXPIRED"}` and no `WWW-Authenticate`. Is the response complete?

**Hint:** Not yet. Per HTTP, `401` requires an appropriate `WWW-Authenticate` challenge; a body error code cannot replace the header.

**Scenario E.** `PATCH` with a stale ETag is rejected. Use `409` or `412`?

**Hint:** If rejected because `If-Match` failed, `412 Precondition Failed` fits. If HTTP preconditions were not the cause and the resource hit a business state conflict, `409 Conflict` may fit.

**Scenario F.** A gateway receives a payment-creation POST; the backend commits, yet the gateway returns `504`. Should the client send a new request with a fresh idempotency key?

**Hint:** No. The business outcome is uncertain. Reuse the same key for the same intent per contract or look up the outcome before initiating a new transaction.

**Scenario G.** A partner sends `Accept: application/json`; server returns `200 OK`, `Content-Type: text/html`, and an HTML error page. Is this consistent?

**Hint:** No. Actual content is an error notice while status claims success; returning HTML instead of JSON also violates expectations if the contract specifies JSON. Fix error status, accurate `Content-Type`, and align gateway/error-handler configs.

## 18. Pre-publication checklist for a status–header–body contract

- [ ] Every business scenario has a **semantically accurate HTTP code**, never hiding failures inside `200 + success=false`.
- [ ] Distinguished `200`, `201`, `202`, and `204` by completion, creation, acceptance, and absence of body.
- [ ] `204`, `205`, `304`, and `HEAD` responses contain no body; `204` omits `Content-Length`.
- [ ] `201` provides consistent access info for the new resource; `Location`, if present, never points internally.
- [ ] `202` includes a clear way to track or interpret progress, never prematurely declaring completion.
- [ ] `304` is used properly with conditional retrieval, validators, and valid cache metadata.
- [ ] `401` includes `WWW-Authenticate`; `405` includes `Allow`; `429`/`503` use `Retry-After` per published policy.
- [ ] `409` and `412` are separated by business conflict vs. failed precondition.
- [ ] `415` and `406` accurately reflect **request Content-Type** vs. **response Accept** directions.
- [ ] Every body carries a `Content-Type` matching actual wire bytes, including compression/metadata where applicable.
- [ ] Error bodies use structured schemas, stable `code`, and `status` matching HTTP status when included.
- [ ] Error responses expose no secrets, stack traces, or unauthorized resource details.
- [ ] Cache headers align with data freshness, per-user/tenant isolation, and ETag mechanics.
- [ ] Timeouts/resets are never disguised as `500`, and writes hitting `504` have a reconciliation path.
- [ ] `Location`, `ETag`, `Retry-After`, and `Cache-Control` headers never contradict the body.
- [ ] Tested the **status–headers–body** triad through public APIs, gateways/caches, and backend versions.
- [ ] Evaluated status, header, or schema changes for backward compatibility with older clients.

## Takeaway

An HTTP response has **three layers of meaning that must agree**: **status code** classifies the communication outcome, **headers** provide metadata and handling directives, and **body** describes the resource or business error. `201` is not `202`; `204` and `304` carry no body; `401` and `405` require their corresponding protocol headers; `409` differs from `412`; and `504` does not prove write side effects did not happen.

Reliable integration APIs never force clients to “guess whether status or JSON is right”. Define **invariants across status, headers, and body** upfront, capture them in docs/OpenAPI, and verify end-to-end through the gateway. That enables clients to handle **success, errors, caching, retries, authorization, and versioning** under one cohesive contract.