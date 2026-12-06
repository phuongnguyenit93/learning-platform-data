# 1xx, 2xx, 3xx, 4xx, 5xx Groups and Interpretation Responsibilities

## 1. Why Are HTTP Status Codes Part of the REST API Contract?

A REST API does not just return JSON. Every HTTP response carries a **status code** indicating the processing outcome at the protocol level. Clients, browsers, proxies, gateways, caches, monitoring tools, and HTTP libraries typically rely on this code to decide whether to continue, display information, redirect, reuse cached data, or retry the request.

In the **INTEGRATION_API_REST** module, learners design APIs based on resources, URIs, HTTP methods, and data contracts. Understanding status codes accurately is the foundation for pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

Consider an orders API:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Authorization: Bearer <access-token>

{"customerId":"c-17","items":[{"sku":"p-2","quantity":2}]}
~~~

When the order is created immediately, a reasonable response can be:

~~~http
HTTP/1.1 201 Created
Location: /orders/ord-123
Content-Type: application/json

{"id":"ord-123","status":"PENDING"}
~~~

The **201** status tells the client that a new resource has been created; **Location** tells it where to access that resource. If the server always returns **200 OK** even for authentication errors, invalid data, and internal failures, clients and infrastructure will struggle to distinguish situations, retry incorrectly, log inaccurately, and monitor inaccurately.

Lesson objectives:

- Classify the five groups **1xx, 2xx, 3xx, 4xx, 5xx** by their protocol semantics.
- Choose the right status code according to the method, resource, and processing outcome.
- Distinguish responsibilities among **server, client, and HTTP intermediaries** when emitting or interpreting a status code.
- Design consistent error payloads, safe caching, and safe retries; describe the contract with OpenAPI.
- Test not only the body but also the status, headers, and failure behavior.

## 2. Where Does the Status Code Appear in an HTTP Response?

In HTTP/1.1, the status appears on the first line of the response. HTTP/2 and HTTP/3 represent the status using the **:status** pseudo-header field instead of a text status line; **the meaning of the code remains the same**.

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order was not found.",
  "instance": "/orders/ord-999"
}
~~~

The first digit of the three-digit code identifies the class. The text such as **Not Found** is the descriptive *reason phrase* in HTTP/1.1; clients should rely on the **numeric code**, not match on the reason string. In HTTP/2 and HTTP/3, the reason phrase is not included in the status in the HTTP/1.1 format.

**The status does not replace the body and headers:**

- The status indicates the outcome category at the HTTP level.
- Headers provide metadata such as **Location**, **Allow**, **ETag**, **WWW-Authenticate**, **Retry-After**, and **Cache-Control**.
- The body presents the resource or structured error details, when the response type permits a body.

For example, **401** is accompanied by an authentication challenge in **WWW-Authenticate**; **405** must list the currently supported methods via **Allow**; **201** can include **Location** to identify the new resource; **304** has no response content and is used for cache validation.

## 3. Overview of the Five Classes

| Class | Common Name | Core Meaning | Examples |
| --- | --- | --- | --- |
| **1xx** | Informational | Interim information; the HTTP exchange is still in progress. | 100 Continue, 101 Switching Protocols, 103 Early Hints |
| **2xx** | Successful | The request was received by the server and successfully processed according to the code's semantics. | 200 OK, 201 Created, 202 Accepted, 204 No Content |
| **3xx** | Redirection | Further action is needed to complete retrieval, or the response supports reusing a cached copy. | 301, 302, 303, 304, 307, 308 |
| **4xx** | Client Error | The server cannot or will not fulfill the request due to an issue tied to the request or a policy applied to the client. | 400, 401, 403, 404, 409, 412, 422, 429 |
| **5xx** | Server Error | The server or intermediary encountered an error or is incapable of fulfilling a valid request under current conditions. | 500, 502, 503, 504 |

This is a **protocol classification**, not a judgment of who is "at fault" organizationally. For example, **429 Too Many Requests** belongs to 4xx even though the rate limit is configured by the server; **504 Gateway Timeout** can be emitted by a gateway when the backend service fails to respond in time. Diagnosing the root cause requires logs, traces, and per-hop information.

A typical HTTP request has **one final response**. One or more **1xx** responses may precede it. Clients must handle interim responses without treating them as the final outcome of the operation.

## 4. The 1xx Class: Information While Processing

The **1xx Informational** class describes interim states during an HTTP exchange. Do not use this class to express "created successfully" or "business job pending" in regular endpoints.

| Code | Meaning | Situation |
| --- | --- | --- |
| **100 Continue** | The client can continue sending the request body after sending headers, in flows using the **Expect: 100-continue** mechanism. | Large uploads, avoiding sending the body when the server already knows it will reject early. |
| **101 Switching Protocols** | The server agrees to switch protocols via the appropriate Upgrade mechanism. | For example, upgrading from HTTP/1.1 to WebSocket. |
| **102 Processing** | The server has received and is processing the request, with no final response yet; tied to extensions such as WebDAV. | Long-running WebDAV operations; rarely used in standard REST APIs. |
| **103 Early Hints** | Early hints about resources that can be preloaded while the server prepares the final response. | Resource preload hints on the web. |

Example illustrating a **100 Continue** flow:

~~~http
PUT /uploads/file-7 HTTP/1.1
Host: api.example.com
Content-Length: 10485760
Expect: 100-continue

HTTP/1.1 100 Continue

... client continues sending 10 MiB of data ...

HTTP/1.1 201 Created
Location: /uploads/file-7
~~~

This example only illustrates the interaction order, not a verbatim TCP capture. If the server rejects based on headers, it can return a final response without sending **100**. Not all clients or reverse proxies expose 1xx responses the same way.

**Important distinction:** when a report generation request has been accepted but is still running in the background, consider **202 Accepted** rather than using **102 Processing** as an asynchronous job contract. **102** is only an interim notification within a single HTTP exchange; **202** is a final response stating that the request has been accepted for further processing.

## 5. The 2xx Class: Success, but What Kind of Success?

| Code | Meaning | Choose When |
| --- | --- | --- |
| **200 OK** | The request succeeded; the resource representation or processing result may be in the body depending on the method. | GET of a resource/list, successful PUT/PATCH returning a representation, POST operation returning a result without creating a new resource per contract. |
| **201 Created** | The request has been fulfilled and resulted in one or more resources being created. | POST creating an order; PUT to a newly created URI. |
| **202 Accepted** | The request has been accepted for processing, is **not yet complete**, and may ultimately fail. | Background report generation, large data imports, queued jobs. |
| **204 No Content** | Success, with no response body. | Successful DELETE; successful PUT/PATCH when the client needs no body. |
| **206 Partial Content** | Returns part of the content matching a valid Range request. | Downloading file/media chunks. |
| **207 Multi-Status** | Represents multiple individual statuses in one response, from the WebDAV extension. | WebDAV operations; should not be used by default for arbitrary REST batches. |

### 5.1. Method and Return Code Pairs

| Request | Outcome | Usually Appropriate Code |
| --- | --- | --- |
| GET /orders/ord-123 | Order found; returns representation. | **200** |
| GET /orders?status=PENDING | No orders found; returns empty list. | **200** with **[]**, do not default to **404** |
| POST /orders | New order created and completed at response time. | **201** with Location |
| POST /exports | Export job accepted, job still processing. | **202** with status tracking path |
| PUT /profiles/u-1 | Existing resource updated; returns new body. | **200** |
| PUT /profiles/u-1 | Updated successfully, no body returned. | **204** |
| PUT /profiles/u-1 | Created a new resource at that URI. | **201** |
| PATCH /orders/ord-123 | Updated successfully, returns new order state. | **200** |
| DELETE /orders/ord-123 | Deleted successfully, no body returned. | **204** |
| GET /files/f-1 with valid Range | Returns requested byte range. | **206** with Content-Range |

A **GET returning an empty list** still successfully retrieves a collection, so it usually returns **200** and an empty list. A **GET on a non-existent single resource** usually returns **404**. This is the difference between a collection resource and an item resource.

### 5.2. 201 Created and Location

~~~http
HTTP/1.1 201 Created
Location: /orders/ord-123
Content-Type: application/json
ETag: "order-v1"

{"id":"ord-123","status":"PENDING"}
~~~

**Location** identifies where to access the new resource in the example. For APIs with a clear URI for the created resource, this header tells the client where the resource was created. Do not return **201** just because "POST was called"; POST can perform operations that do not create a resource.

### 5.3. 202 Accepted for Asynchronous Processing

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/job-47
Content-Type: application/json
Retry-After: 5

{"jobId":"job-47","state":"QUEUED"}
~~~

The client can then call:

~~~http
GET /jobs/job-47 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"job-47","state":"FAILED","reason":"SOURCE_UNAVAILABLE"}
~~~

The **200** on the second GET means **retrieving the job resource succeeded**, not that the business job succeeded. The business state of the job is in the **state** field; retrying the job or taking next actions must follow the API contract. **202** is not a promise that the background job will definitely succeed.

### 5.4. 204 No Content and the Body

A **204** response carries no response content. If the API wants to return result JSON, choose **200** or another appropriate code. Do not return:

~~~http
HTTP/1.1 204 No Content
Content-Type: application/json

{"success":true}
~~~

This is a flawed design because the body contradicts the semantics of **204**. Similarly, the final response to a **HEAD** request contains no body, even though the status may be 200, 404, or another appropriate code.

## 6. The 3xx Class: Redirection and Cache Revalidation

| Code | Meaning | Notes |
| --- | --- | --- |
| **300 Multiple Choices** | Multiple representations or targets can be chosen. | Rarely used in typical REST APIs. |
| **301 Moved Permanently** | The resource has a new permanent URI. | Some historical user agents may change POST to GET when redirecting; do not rely on preserving the method. |
| **302 Found** | The resource is temporarily available at a different URI. | Also has historical behavior of converting POST to GET. |
| **303 See Other** | Directs the client to retrieve another resource using GET (or HEAD). | Suitable after POST to point to a result page/status resource. |
| **304 Not Modified** | Conditional cache request indicates the stored representation is still usable. | **No body returned**; only meaningful in appropriate conditional requests. |
| **307 Temporary Redirect** | Temporary redirect that **preserves the request method**. | Suitable when you do not want POST automatically changed to GET. |
| **308 Permanent Redirect** | Permanent redirect that **preserves the request method**. | Consider caching and older clients when changing URIs permanently. |

### 6.1. Redirection Is Not Always Safe to Follow Automatically

Suppose a client sends a POST with a body to an endpoint that needs to change its address. **307/308** instruct the client to keep the same method and content when resending to the target. With **301/302**, converting POST to GET has historically existed in many clients; if the application depends on preserving POST, choose a code with clear semantics and test actual clients.

In authenticated APIs, you must consider the scope of forwarding Authorization/cookies when changing hosts. Never let user-controlled parameters become an **open redirect** to untrusted domains; strictly validate against an allowlist of valid hosts/URIs.

### 6.2. 304 Not Modified Does Not Mean "Resource Does Not Exist"

~~~http
GET /products/p-10 HTTP/1.1
If-None-Match: "product-v8"

HTTP/1.1 304 Not Modified
ETag: "product-v8"
Cache-Control: private, max-age=60
~~~

The client or cache already has the representation with the matching ETag, so it can continue using that copy according to caching rules. The server **does not resend the full JSON**. Conversely, if the resource does not exist, consider **404**, not **304**.

Cacheability depends on the method, validators, and cache metadata under HTTP standards. Not every 2xx or 3xx response is automatically cached; you need to design **Cache-Control**, ETag, or Last-Modified appropriately for data sensitivity and update behavior.

## 7. The 4xx Class: Issues with the Request, Preconditions, or Access Rights

This is the most common class in API error contracts. It is essential to distinguish syntax errors, authentication errors, permissions, resource state, update preconditions, and rate limits.

| Code | Meaning | Examples and Usage |
| --- | --- | --- |
| **400 Bad Request** | The server cannot process the request due to invalid syntax or structure. | Unparseable JSON, invalid parameter format. |
| **401 Unauthorized** | Missing or invalid authentication credentials for a protected resource. | Missing bearer token or expired token; server sends appropriate WWW-Authenticate. |
| **403 Forbidden** | The server understands the request but refuses to authorize it. | Authenticated user lacks permission to modify another tenant's order. |
| **404 Not Found** | No current representation of the resource is found, or the server chooses not to disclose its existence. | GET /orders/non-existent. |
| **405 Method Not Allowed** | The resource exists, but the method is not supported on the target resource. | POST to a GET-only endpoint; response includes an Allow header. |
| **406 Not Acceptable** | No representation satisfies the Accept criteria. | Client only accepts a format the server cannot produce. |
| **408 Request Timeout** | The server did not receive a complete request within its timeout window. | Client sends the request too slowly; distinguish from gateway timeout. |
| **409 Conflict** | The request conflicts with the current state of the resource. | Cancelling an already shipped order, creating a resource violating a uniqueness constraint. |
| **410 Gone** | The resource is no longer available and this condition is known to be permanent. | A resource that has been intentionally retired. |
| **412 Precondition Failed** | A client-supplied precondition (such as If-Match) evaluated to false. | ETag no longer matches during concurrent update. |
| **413 Content Too Large** | The request payload exceeds the allowed limit. | Upload larger than the system threshold. |
| **415 Unsupported Media Type** | The content format is not supported. | Sending XML to a JSON-only endpoint. |
| **416 Range Not Satisfiable** | The requested byte range cannot be served. | Range exceeds resource size. |
| **422 Unprocessable Content** | The media type is understood and syntax is valid, but the content cannot be processed according to its instructions. | Negative quantity in an order if the contract uses 422 for semantic validation errors. |
| **428 Precondition Required** | The server requires the client to send a precondition before acting. | Requiring If-Match on PATCH to prevent lost updates. |
| **429 Too Many Requests** | The client has sent too many requests within a given window or quota. | Rate limiting by API key, tenant, or IP; may include Retry-After. |
| **431 Request Header Fields Too Large** | Total or individual header fields exceed the size limit. | Cookie/header too large. |
| **451 Unavailable For Legal Reasons** | Resource is unavailable due to legal demands. | Restrictions under applicable law. |

An application does not need to use every code. The contract should be consistent and document which codes are emitted and what error payloads look like so clients can handle them. Rarer codes should be used accurately when their exact semantics apply.

### 7.1. 400 vs. 422: Syntax vs. Meaningful Content

Example:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"quantity":
~~~

The JSON body is truncated and cannot be parsed; **400 Bad Request** fits.

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"sku":"p-2","quantity":-3}
~~~

The JSON can be parsed, but a negative quantity violates order rules. **422 Unprocessable Content** is a clear choice; many APIs also standardize validation errors under **400**, provided this is documented and applied consistently. If the content is valid but conflicts with system state (for example, insufficient inventory at processing time), consider **409 Conflict** and document the specific rule.

Do not turn every business error into **500**; the server is functioning normally when it rejects an invalid request.

### 7.2. 401 vs. 403: Authentication Is Different from Authorization

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{"title":"Authentication required","status":401}
~~~

- **401:** the client needs to supply or refresh valid authentication credentials; the name "Unauthorized" is misleading, as the actual meaning relates to **authentication**. A server returning 401 must include an applicable authentication challenge in **WWW-Authenticate**.
- **403:** the server refuses access even after understanding the request; resending the same credentials usually does not help. It can apply to disallowed clients regardless of specific authentication state.
- **404 instead of 403:** some systems want to hide the existence of sensitive resources. This must be a consistent security and contract decision, without accidentally leaking resource existence through body messages, timing, or secondary endpoints.

### 7.3. 405 vs. 501: Wrong Method or Server Not Yet Supporting It?

If the server recognizes the method but does not allow it on a specific resource, return **405 Method Not Allowed** with **Allow**:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Type: application/problem+json

{"title":"Method not allowed","status":405}
~~~

If the server does not recognize or does not support the functionality required by the method server-wide, **501 Not Implemented** may be appropriate. This is not a way to shift all method errors to 5xx; an endpoint that forbids POST is usually 405.

### 7.4. 409 and 412: Two Different Concurrency Scenarios

**409 Conflict:** the operation is incompatible with the resource's state:

~~~http
POST /orders/ord-123/cancel HTTP/1.1

HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"title":"Order cannot be cancelled","status":409,
 "detail":"The order has already been handed over to the carrier."}
~~~

**412 Precondition Failed:** the client sent an update precondition that is no longer satisfied:

~~~http
PATCH /orders/ord-123 HTTP/1.1
If-Match: "order-v5"
Content-Type: application/merge-patch+json

{"deliveryNote":"Call before delivery"}

HTTP/1.1 412 Precondition Failed
ETag: "order-v6"
~~~

Suppose the client read version v5, but the server has already moved to v6. Failing the **If-Match** precondition and returning **412** prevents the client from accidentally overwriting someone else's changes. For APIs that require conditional updates, omitting **If-Match** altogether can result in **428 Precondition Required**. If using a custom business version mechanism instead of HTTP conditional headers, 409 may be needed per contract; do not conflate the two mechanisms.

### 7.5. 404, 410, and Empty Lists

- **404:** GET of a resource by ID not found, without necessarily knowing whether it was permanently deleted.
- **410:** the resource once existed and the server knows it is permanently unavailable; may fit APIs for retired resources.
- **200 + []:** a valid collection query that matches zero items. Do not equate an empty collection with a non-existent URI.
- **DELETE on a non-existent resource:** returning either 404 or 204 can be a valid contract choice; the *idempotency* of DELETE concerns the effect of multiple calls, not requiring every call to return the same status. Document the API's choice clearly.

## 8. The 5xx Class: Errors at the Server or Intermediary

| Code | Meaning | When to Use |
| --- | --- | --- |
| **500 Internal Server Error** | The server encountered an unexpected condition preventing it from fulfilling the request. | Uncategorized processing errors, unexpected exceptions. |
| **501 Not Implemented** | The server does not support the functionality required to fulfill the request. | Unrecognized or unsupported HTTP method/capability. |
| **502 Bad Gateway** | The gateway/proxy received an invalid response from an upstream server while serving the request. | Reverse proxy encounters a malformed or invalid upstream response. |
| **503 Service Unavailable** | The server is temporarily unable to handle the request due to overload or maintenance. | Service temporarily down or out of capacity; may send Retry-After. |
| **504 Gateway Timeout** | The gateway/proxy did not receive a timely response from an upstream server. | API gateway times out calling a dependent service. |
| **507 Insufficient Storage** | The server cannot store the representation needed to complete the request (from WebDAV). | Specific storage scenarios when semantics apply. |

### 8.1. 500, 502, 503, and 504 Are Not Interchangeable

Consider a request:

~~~mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> O[Orders Service]
    O --> D[(Database)]
~~~

- If **Orders Service** encounters an unexpected error in internal logic, the final response can be **500**.
- If **Gateway** receives a protocol-invalid upstream response while acting as a gateway, it can emit **502**.
- If **Gateway** waits for **Orders Service** longer than the configured timeout, it can emit **504**.
- If a server is intentionally temporarily unavailable due to maintenance or overload, **503** may be appropriate; **Retry-After** can suggest when to retry.

Distinguish codes by **emitting component** and **observable cause**. For example, a DB timeout inside an application does not automatically mean the application should return **504**: 504 describes a server acting as a gateway/proxy that did not receive a timely response from an upstream server. In multi-tier systems, the final code may be emitted by the gateway rather than the application controller.

### 8.2. 503 and Retry-After

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json

{"title":"Service temporarily unavailable","status":503}
~~~

**Retry-After: 60** suggests the client wait at least around 60 seconds before retrying the request, per the contract and retry strategy. This header can also contain an HTTP-date timestamp. It does not guarantee the service will be healthy after 60 seconds; clients still need retry limits, timeouts, backoff, and call budgets.

**Never include stack traces, secrets, SQL, or tokens in a 5xx body.** Diagnostic details should be stored securely in logs/traces with a correlation ID; the client receives a stable error code and a description that does not leak sensitive data.

## 9. Choose Status by Actual Outcome, Not Endpoint Name

One way to analyze a REST request is:

~~~mermaid
flowchart TD
    A[Request arrives at API] --> B{Authentication valid?}
    B -->|Missing / invalid| C[401 + WWW-Authenticate]
    B -->|Yes, or public endpoint| D{Access permitted?}
    D -->|No| E[403 or 404 to hide existence]
    D -->|Yes| F{Syntax / media type valid?}
    F -->|Syntax error| G[400]
    F -->|Unsupported media type| H[415]
    F -->|Valid| I{Processing conditions met?}
    I -->|Semantic validation error| J[422 or 400 per contract]
    I -->|State conflict| K[409]
    I -->|If-Match mismatch| L[412]
    I -->|Processed| M{Outcome?}
    M -->|Resource created| N[201 + Location]
    M -->|Accepted for background processing| O[202]
    M -->|Has representation| P[200]
    M -->|No body| Q[204]
~~~

This diagram is a **decision framework for common scenarios**, not covering 1xx, 3xx, 404/405/406/429, or 5xx errors. The order of authentication and body checks can also vary depending on security design; the server may use 404 to hide a resource or reject early due to size/rate limits. What must hold is that **the status matches what actually happened and the published contract**.

**Example for an order check operation:**

| Scenario | Suggested Code | Reason |
| --- | --- | --- |
| GET /orders/42, resource exists | 200 | Successfully retrieved |
| GET /orders/42, not found | 404 | Resource by ID does not exist |
| GET /orders?customerId=1, empty set | 200 | Collection queried successfully |
| POST /orders creates new resource | 201 | Created successfully; Location points to the new order |
| POST /orders queued and not yet processed | 202 | Accepted, not yet completed |
| POST /orders, malformed JSON | 400 | Request could not be parsed |
| POST /orders, missing permission to create order | 403 | Action denied |
| POST /orders, violates existing order state | 409 | State conflict |
| PATCH /orders/42 with stale ETag | 412 | Update precondition failed |
| API gateway receives no timely upstream response | 504 | Timeout while acting as a gateway |

## 10. Who Is Responsible for Emitting and Interpreting Status Codes?

HTTP is a multi-layer protocol. It is important to distinguish **where the status is decided**, **where the final response is emitted**, and **where the next action is interpreted**.

| Role | Primary Responsibility | Common Mistakes |
| --- | --- | --- |
| **Origin application/API** | Choose code from business outcome and protocol conditions; return consistent headers/body; do not leak secrets. | Always returning 200 and hiding errors in JSON; returning 500 for validation errors. |
| **Framework/middleware** | Handle parsing, negotiation, authentication, authorization, method routing, and exception mapping. | Defining errors in controllers but forgetting pre-controller errors emitted by security filters/gateways. |
| **Gateway/reverse proxy/load balancer** | Enforce limits, route traffic, handle upstreams, and possibly emit 4xx/5xx itself. | Mistaking 502/504 for controller-generated errors; rewriting statuses and losing semantics. |
| **Client/SDK** | Inspect status and headers, interpret payload per contract, handle redirects/cache/auth/retries properly. | Only parsing JSON and checking a success field; infinitely retrying all 5xx/POST requests. |
| **Cache/CDN** | Enforce cache policies, ETag conditions, freshness lifetimes, and proper invalidation. | Caching sensitive data or serving stale data violating business requirements. |
| **Monitoring/operations** | Track 4xx/5xx rates, latency, breakdowns by route, upstream, and root cause. | Treating all 4xx as server errors; failing to distinguish proxy-emitted statuses. |

### 10.1. A Status Code Alone Is Not Enough for the Client

The client must also read headers and contract details:

- **201 + Location:** retrieve the new resource URI to GET or link to it.
- **202 + job path:** track background status; do not assume the final outcome succeeded.
- **301/308 + Location:** evaluate the redirect target and security before following.
- **304 + ETag/cache metadata:** retain or update the cached entry according to HTTP rules.
- **401 + WWW-Authenticate:** decide to supply/refresh credentials while avoiding infinite login loops.
- **405 + Allow:** discover which methods are accepted.
- **412:** fetch the new version and reconcile changes; do not blind-overwrite.
- **429/503 + Retry-After:** delay and cap retry attempts.

**Status codes are shared protocol signals; UX and business decisions are the client's responsibility according to the API contract.** For example, when GET on a job returns 200 with a state field of FAILED, the client must display that the job failed even though the HTTP query succeeded.

### 10.2. When a Proxy Changes the Status Code

If a client receives 504, the gateway may have timed out while the upstream application is still processing. A write request **may have already committed** even though the client saw an error. Never deduce "504 means the business operation definitely failed." For payment or order creation POSTs, the client needs an idempotency key or a way to look up transaction status before resending.

Logs should include at least a request ID/trace ID, HTTP method, templated route, status emitted by origin, status observed at gateway, upstream duration, internal error code, and timestamp. Do not log tokens, personal data, or full sensitive bodies.

## 11. Designing Structured Errors with Problem Details

To enable consistent client error handling, you can use **Problem Details for HTTP APIs** per **RFC 9457**, with media type **application/problem+json**.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7ad

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order has already shipped and cannot be cancelled.",
  "instance": "/orders/ord-123/cancel",
  "code": "ORDER_ALREADY_SHIPPED",
  "requestId": "req-7ad"
}
~~~

Key fields:

- **type:** identifies the problem type; may link to documentation explaining the error and resolution.
- **title:** short, stable summary of the problem type.
- **status:** copy of the HTTP status code for convenience when reading the body; **does not replace the actual response status**.
- **detail:** description of the specific occurrence, suitable for users or developers.
- **instance:** identifies the specific occurrence or error target as defined by the API.
- **code/requestId:** custom extension fields for programmatic handling and incident lookup.

Do not use changeable localized messages as keys for client control logic. Put a **stable code/type** in the contract; the detail text can be localized. Never expose internal implementation details, stack traces, DB schemas, tokens, or unnecessary personal data.

### 11.1. Multi-Field Validation Errors

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "The order data is invalid.",
  "invalidParams": [
    {"name": "items[0].quantity", "reason": "Must be greater than 0"},
    {"name": "currency", "reason": "This currency code is not supported"}
  ]
}
~~~

**invalidParams** is an illustrative extension field, not a required field in Problem Details. If the application chooses 400 for this kind of validation, update the status line, the status field, and the contract documentation consistently.

## 12. Retries, Idempotency, and Caching Directly Depend on Status Codes

### 12.1. Do Not Retry Mechanically by Status Class

| Outcome | Usually Reasonable Client Action | Conditions to Check |
| --- | --- | --- |
| **200/201/204** | Record success per operation semantics. | Save Location/ETag if present; do not parse body of 204. |
| **202** | Track background processing status. | Have polling/webhook endpoint, cap polling frequency. |
| **304** | Use cached representation per rules. | Have cached entry and matching validator. |
| **400/422** | Fix request based on validation info. | Do not repeatedly retry identical request. |
| **401** | Perform valid authentication flow. | Avoid infinite token refresh loops. |
| **403/404/409/412** | Handle permission, missing resource, conflict, or version mismatch. | Do not auto-retry with the same data without changes. |
| **429** | Backoff/rate limit, respect Retry-After. | Quotas per user, tenant, or client. |
| **500/502/503/504** | May perform bounded retries after confirming safety. | Must consider already-committed side effects, idempotency, and Retry-After. |

If the connection drops or a gateway times out, the client may **not know** whether the server processed the request. For order creation or payment commands, automatic retries can create duplicate side effects.

**Idempotency keys** are a contract design pattern for sensitive POST requests:

~~~http
POST /payments HTTP/1.1
Idempotency-Key: pay-req-7ad
Content-Type: application/json

{"orderId":"ord-123","amountMinor":199900}
~~~

The server must store the mapping among key, client scope, payload, and outcome according to policy. When the client resends the same key and same operation, the server returns the corresponding outcome without executing the payment a second time; the same key with a different payload must be detected and handled consistently (for example, 409 per contract). Locking/result storage, key TTL, concurrent request handling, and data security all need explicit design.

**Idempotency on an HTTP method** does not mean every call returns the same response status: repeated DELETE calls may return 204 then 404. What matters is that the intended effect of identical repeated calls does not change state beyond the first call per idempotency semantics.

### 12.2. Cache According to HTTP Semantics

- **GET/HEAD** are the primary cacheable methods; responses depend on status, headers, and cache rules.
- **ETag/If-None-Match** enables the server to return 304 when the representation has not changed.
- **Cache-Control: private** restricts caching to a single client; **no-store** instructs caches not to store the response, especially appropriate for sensitive data when needed.
- **404** and certain other statuses can be cached under HTTP rules, including heuristically under suitable conditions. If a resource might appear shortly afterward, proactively configure caching to prevent stale 404s from persisting.
- **401/403** involve user-specific context; check cache policies and Authorization handling to avoid sharing responses across users/tenants.

Never attach 200 to every response just to make "CDN caching easier." Caching depends on many factors; wrong status codes break client semantics and complicate troubleshooting.

## 13. Practice with Java/Spring: Statuses in Controllers and Error Handlers

### 13.1. Controller Returning 201, 200, 404, and 204

A condensed example with Spring MVC/Spring Boot (OrderService, OrderView, and CreateOrderRequest classes are assumed to exist):

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import jakarta.validation.Valid;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderView order = service.create(request);
        URI location = URI.create("/orders/" + order.id());
        return ResponseEntity.created(location).body(order);
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(@PathVariable UUID id) {
        return service.findById(id)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(@PathVariable UUID id) {
        service.deleteIfPresent(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

In this example, **POST** returns **201** and Location, **GET** returns **200** or **404**, and **DELETE** returns **204** under an idempotent deletion policy. If system rules require reporting 404 when deleting a non-existent resource, update the service/controller and documentation accordingly. The **id** field is a UUID in this example; real payloads may use another identifier.

### 13.2. Mapping Business Errors to ProblemDetail

Spring Framework supports **ProblemDetail** in modern versions. Example:

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorHandler {
    @ExceptionHandler(OrderConflictException.class)
    ResponseEntity<ProblemDetail> conflict(OrderConflictException ex) {
        ProblemDetail problem =
                ProblemDetail.forStatusAndDetail(
                        HttpStatus.CONFLICT,
                        "The current state does not allow this operation.");
        problem.setTitle("Order state conflict");
        problem.setType(URI.create(
                "https://api.example.com/problems/order-state-conflict"));
        problem.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
~~~

In real systems, you need consistent mappings for validation, body parse errors, missing resources, conflicts, missing update preconditions, and unexpected errors. **401/403** responses may be handled by the **Spring Security** layer before reaching a controller; to get consistent bodies, configure **AuthenticationEntryPoint/AccessDeniedHandler** and verify the gateway if present.

Do not catch all exceptions and return **200** with JSON containing an error field. Uncategorized errors should be logged in the right place with a safe 5xx response; known business errors should be mapped to semantically accurate 4xx codes.

### 13.3. Describing Statuses in OpenAPI

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    post:
      summary: Create an order
      responses:
        "201":
          description: Order created
          headers:
            Location:
              description: URI of the new order
              schema:
                type: string
                format: uri-reference
        "400":
          description: Invalid request
        "401":
          description: Missing or invalid authentication credentials
        "409":
          description: Conflict with current state
        "422":
          description: Order content cannot be processed
        "429":
          description: API rate limit exceeded
        "500":
          description: Unexpected server error
~~~

This is an **illustrative excerpt of the responses section**, not a complete API specification: production also needs requestBody, schemas, securitySchemes, content for each body, and codes that proxies may emit. OpenAPI should describe responses that clients need to handle; do not declare only 200 when the API has authentication, authorization, and conflict rules.

## 14. Testing Status and Header Contracts

### 14.1. Test Matrix

| Scenario | Request | Expected Assertions |
| --- | --- | --- |
| Query existing resource | GET /orders/valid-id | 200, JSON matches schema, right Content-Type |
| Item not found | GET /orders/missing-id | 404, Problem Details if defined |
| Empty list | GET /orders?status=NONE | 200, body is an empty collection |
| Create order | valid POST /orders | 201, valid Location, resource can be retrieved via GET |
| Background job | POST /exports | 202, status tracking details |
| Deletion complete | DELETE /orders/id | 204, **no body** |
| Unauthenticated | GET protected endpoint without token | 401, appropriate WWW-Authenticate |
| Insufficient permission | GET/PATCH cross-tenant resource | 403 or 404 per defined policy |
| Method rejected | POST to read-only resource | 405 and Allow |
| Wrong media type | POST with unsupported Content-Type | 415 |
| Stale ETag | PATCH with old If-Match | 412, resource state not overwritten |
| Validation | POST negative quantity | 422 or 400 matching docs |
| Rate limit | Send above test threshold | 429, backoff/Retry-After if applicable |
| Upstream timeout | Simulate gateway timeout | 504 at gateway, logs/traces pinpoint source |
| Service maintenance | Test outage mode | 503, Retry-After if present |
| Cache validation | GET with matching If-None-Match | 304, no body sent, cache reuses properly |

### 14.2. curl and Spring MockMvc Examples

~~~bash
# -i displays status line and headers to verify the contract.
curl -i https://api.example.com/orders/ord-123

# Send cache condition; expect 304 if ETag still matches.
curl -i -H 'If-None-Match: "order-v1"' \
  https://api.example.com/orders/ord-123
~~~

Minimal Spring MVC test example:

~~~java
mockMvc.perform(
        post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"customerId\":\"c-17\",\"items\":[{\"sku\":\"p-2\",\"quantity\":2}]}"))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"));

mockMvc.perform(get("/orders/{id}", missingOrderId))
    .andExpect(status().isNotFound());
~~~

**Note:** the MockMvc example assumes the service accepts the provided SKU and customerId and the endpoint allows test requests; when Spring Security is enabled, tests must include valid authentication credentials. You also need body/schema checks, 401/403, 409/412, 429, caching, and integration tests passing through security filters/gateways. MockMvc tests the controller/Spring layer, but does not replace testing proxies, CDNs, and production networks.

### 14.3. Test Behavior, Not Just Three Digits

An API that returns 201 without an actual resource, or 202 without a way to check job completion, is still a poor design even if the digits are right. A test suite should verify:

1. Key headers and body match the status code; 204/304 have no body.
2. Newly created entities are readable from Location; the returned path contains no untrusted host.
3. On 401, the client receives an authentication challenge; on 403, access is denied across tenants.
4. Concurrent updates with a stale ETag do not lose committed modifications.
5. Retrying after a timeout does not create duplicate orders or payments.
6. Caching and conditional GET properly use ETag/Cache-Control.
7. Gateway-emitted errors are measured at the right hop and handled by clients per contract.

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Harm | Fix |
| --- | --- | --- |
| Always return 200 with errors inside the body | SDKs, proxies, metrics, and retry logic miss protocol errors. | Use semantically accurate 4xx/5xx codes, plus stable business error codes. |
| Use 500 for all validation errors | Falsely signals server failure; retries may be pointless. | Distinguish parse, validation, permission, and conflict errors using 4xx. |
| Return 401 when authenticated but lacking permission | Clients may loop refreshing tokens without resolving the issue. | Distinguish 401 authentication from 403 authorization. |
| Return 404 for an empty collection | Clients mistake the collection endpoint for non-existent. | Return 200 with an empty collection for valid queries. |
| Use 201 for an unfinished POST | Clients assume the resource is already ready. | Use 202 and a tracking path for background jobs. |
| Use 204 with JSON | Violates No Content semantics. | Choose 200 if a body must be returned. |
| Return 409 for ETag mismatch when contract uses If-Match | Loses standard HTTP conditional semantics. | Return 412 for failed preconditions. |
| Gateway timeout followed by unlimited client POST retries | Creates duplicate resources/payment side effects. | Idempotency keys, status lookup, bounded retries. |
| Cache all statuses under the same TTL | Leaks sensitive data or holds 404/200 for too long. | Design Cache-Control and validators per resource type. |
| Right status, but error body contains stack trace | Leaks internals and sensitive data. | Safe Problem Details and internal logs/traces. |

## 16. Practice Scenario: Multi-Tier Ordering API

A mobile app calls an ordering API through a gateway. The server uses Spring; order creation runs synchronously, while e-invoice generation runs in the background. All endpoints require a bearer token. The API uses ETags on orders and per-user rate limiting.

Choose codes for the following situations before checking the solutions:

1. An unauthenticated user calls GET /orders/ord-1.
2. An authenticated user calls GET on another tenant's order where policy does not hide existence.
3. GET /orders?status=PAID finds no matching orders.
4. POST /orders creates a new order and returns its ID.
5. POST /orders/ord-1/invoice requests invoice generation, and the system queues the job.
6. PATCH /orders/ord-1 with If-Match containing an old version's ETag.
7. POST /orders sends a negative quantity in valid JSON.
8. A client calls the API beyond its temporary rate limit.
9. The gateway times out calling order-service without receiving a result.
10. GET /orders/ord-1 has If-None-Match matching the current ETag.

**Suggested answers and interpretation responsibilities:**

| # | Code | Reason and Client Action |
| --- | --- | --- |
| 1 | **401** | Authentication required; read WWW-Authenticate and perform login/token flow. |
| 2 | **403** | Identity verified, but lacks permission; do not retry with the same permissions. |
| 3 | **200** | An empty collection is a valid query result; return []. |
| 4 | **201** | Resource created; Location points to the new resource. |
| 5 | **202** | Background job accepted, not yet done; track the job. |
| 6 | **412** | If-Match failed; fetch the new version and reconcile before re-editing. |
| 7 | **422** | Syntactically valid content that cannot be processed; 400 can also fit if the validation contract is consistent. |
| 8 | **429** | Slow down, back off; use Retry-After if provided by the server. |
| 9 | **504** | Gateway did not receive a timely response; check transaction state before retrying write commands. |
| 10 | **304** | Cached representation is still valid per condition; no body returned. |

An advanced case: the first order-creation POST commits, but the gateway returns 504; the second time, the client sends the same **Idempotency-Key**. The final outcome must not create a second order. The API can return the same stored result from the first attempt per policy, with the status reflecting the recorded outcome. Do not conclude from a 504 that the first write failed.

## 17. Status Code Design and Review Checklist

- [ ] Each endpoint lists statuses by method and actual outcome, documented in OpenAPI.
- [ ] 1xx is understood as interim information; not confused with 202 for background processing.
- [ ] GET item, GET empty collection, POST creation, PUT/PATCH, and DELETE have appropriate statuses.
- [ ] No body is returned for 204 or 304; 201 and 202 responses include the details needed to continue interacting.
- [ ] Redirects 301/302/303/307/308 are chosen with awareness of method preservation and security.
- [ ] 401 includes WWW-Authenticate; 403 reflects authorization; 405 includes Allow.
- [ ] Parse, media type, validation, conflict, and precondition errors are clearly separated.
- [ ] 5xx errors are categorized by emitting component, avoiding overriding gateway statuses without reason.
- [ ] Error payloads are structured with stable error codes and expose no sensitive information.
- [ ] Retries have backoff/limits; sensitive write operations have deduplication and status lookup.
- [ ] Caching, ETag, Cache-Control, and access rights are tested together.
- [ ] Monitoring distinguishes 4xx/5xx by route and hop; traces exist to find root causes.
- [ ] Tests verify status, headers, body, resource behavior, consistency, and security rather than only comparing status digits.

**Core takeaway:** **1xx** reports exchange progress; **2xx** expresses how an operation succeeded; **3xx** redirects or supports caching; **4xx** indicates the request cannot be fulfilled under current conditions; **5xx** indicates an error or unavailability on the server/intermediary side. **The server is responsible for choosing and emitting semantically accurate codes; the client is responsible for interpreting statuses, headers, and the contract; gateways and caches can participate in or generate responses.** Only when every layer respects these semantics can a REST API be reliably consumed, tested, scaled, and operated.
