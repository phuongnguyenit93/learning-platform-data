# Meanings of the 1xx, 2xx, 3xx, 4xx, and 5xx Status Code Classes

## 1. Why are HTTP status codes part of an API contract?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: the caller sends a request, and the provider processes it and returns a response following rules understood by both sides. Alongside the exchanged data, HTTP method, URL, and headers, the **HTTP status code** indicates the request processing outcome at the protocol level.

An HTTP status code is a **three-digit** number. The first digit identifies its **class**, helping the client decide whether to continue, read the result, redirect, fix the request, or handle an incident. For example:

- **200 OK**: the server processed the request successfully.
- **201 Created**: a new resource has been created.
- **404 Not Found**: the server did not find the requested resource, or does not want to disclose its existence.
- **503 Service Unavailable**: the service is currently unable to handle the request, typically due to a temporary condition.

The status code answers **“what happened to the HTTP request?”**; the response body provides **data or details**, while response headers provide **metadata** such as content type, resource location, caching policy, or when to retry. You should not read only the body and ignore the status and headers.

### The big picture

| Class | Class name | Core meaning | Common client handling |
| --- | --- | --- | --- |
| **1xx** | Informational | Interim information: the request is being processed or requires switching protocols | Continue the flow; usually handled by the HTTP stack |
| **2xx** | Successful | The request was accepted and processed successfully according to each code's meaning | Read the result; store resource info or track the operation if needed |
| **3xx** | Redirection | A further step is needed, such as accessing a different URL or using a cached copy | Read **Location** and related headers; control redirection |
| **4xx** | Client Error | The request cannot be fulfilled due to caller-side conditions, access permissions, or resource state | Fix input, authenticate, change state, or wait per rate limits |
| **5xx** | Server Error | The server or an intermediary encountered an error while fulfilling the request | Record the incident; retry in a controlled manner when appropriate |

**Note:** The names “client error” and “server error” describe the semantics of the response, not an absolute verdict on who is at fault. For instance, a client may receive 404 because it called the wrong path, or because the resource was just deleted; a 502 may be caused by an upstream dependency failing.

## 2. Class 1xx — Interim information

**1xx** codes convey temporary information while the HTTP exchange is still in progress. They are generally **not the final response** for a request; the server may subsequently send a terminating response from another class. Most HTTP libraries handle 1xx internally, so API developers rarely observe them directly.

| Code | Meaning | Applicable case |
| --- | --- | --- |
| **100 Continue** | The server agrees to let the client continue sending the request body | Client uses **Expect: 100-continue** before sending a large payload |
| **101 Switching Protocols** | The server accepts switching to another protocol via the appropriate upgrade mechanism | Connection upgrade handshake, e.g. WebSocket over HTTP/1.1 |
| **103 Early Hints** | Sends early hints about resources that may need to be loaded | Optimizing web content loading; rare in pure JSON APIs |

For example, when uploading a large file, the client may send headers first:

~~~http
POST /uploads HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
Content-Length: 104857600
Expect: 100-continue
~~~

If the server responds with **100 Continue**, the client can begin sending the body. The server must still send a final response, such as **201 Created** if the resource is created or an appropriate error code. **100 does not mean the upload succeeded.**

## 3. Class 2xx — Request succeeded, with different levels of completion

The **2xx** class indicates that the request achieved a successful outcome according to the semantics of the corresponding status. The distinction to keep in mind is that **“succeeded” does not always mean “all background work is finished”**.

| Code | Meaning | Typical API design |
| --- | --- | --- |
| **200 OK** | Request executed successfully | GET retrieving data; PUT/PATCH returning updated resource; POST returning a result |
| **201 Created** | One or more new resources were created | POST creating an order; usually includes the **Location** header |
| **202 Accepted** | Request accepted for processing, but **not yet completed** | Report exports, bulk data imports, queue processing |
| **204 No Content** | Succeeded and **no response body** | Successful DELETE; update without needing to return content |
| **206 Partial Content** | Returns part of the content per a range request | File download with **Range** and **Content-Range** |

### How do 200, 201, 202, and 204 differ?

**Successful GET — 200 OK:**

~~~http
GET /orders/742 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-742-v3"

{"id":"742","status":"paid","total":350000}
~~~

The client can read the body according to **Content-Type** and use **ETag** for caching or conditional updates.

**Resource creation — 201 Created:**

~~~http
HTTP/1.1 201 Created
Location: /orders/743
Content-Type: application/json

{"id":"743","status":"pending"}
~~~

**201** confirms the resource has been created. **Location** lets the client know the URI of the new resource. When designing an API, clearly specify this URI and the body structure in the contract.

**Asynchronous operation — 202 Accepted:**

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/import-91
Content-Type: application/json

{"jobId":"import-91","status":"queued"}
~~~

**202** only confirms the request was **accepted for processing**; the operation may later succeed or fail. The API should provide a way to query operation status, such as **GET /jobs/import-91**, rather than letting the client treat 202 as the final business outcome.

**Successful deletion — 204 No Content:**

~~~http
HTTP/1.1 204 No Content
~~~

A **204** response **must not contain a message body**. The client should not attempt to parse JSON from an empty response. Similarly, the **HEAD** method returns only the headers of the corresponding response without sending a response body.

## 4. Class 3xx — Redirection and using cached copies

The **3xx** class indicates that the client needs to take further action to complete retrieval. Not every 3xx code points to a different address: **304 Not Modified** specifically relates to caching.

| Code | Meaning | Important notes |
| --- | --- | --- |
| **301 Moved Permanently** | Resource moved permanently | Client may update the URL; historical method handling in some clients may change POST to GET |
| **302 Found** | Resource temporarily at another URL | Do not use when method/body preservation must be guaranteed |
| **303 See Other** | Retrieve the result at another URI using GET (or HEAD) | Useful after POST to retrieve a result/status page |
| **304 Not Modified** | Stored representation is still valid for the conditional request | Use cached copy; **no response body** |
| **307 Temporary Redirect** | Temporary redirect, **preserving method and body** | Useful when temporarily redirecting PUT/POST receivers |
| **308 Permanent Redirect** | Permanent redirect, **preserving method and body** | Useful when changing endpoints while keeping request semantics |

Endpoint change example:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/v2/orders/742
~~~

If the client is sending **PUT**, **308** requires the client to keep the same method when sending to the new URL. With **301/302**, many clients have historical behavior that converts some POSTs to GET; therefore **307/308** are clearer choices when method and body must be preserved.

Cache validation example with ETag:

~~~http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: private, max-age=60
~~~

**304** means the client can reuse a valid stored representation under HTTP caching mechanisms; the server does not resend the data. This helps **reduce bandwidth and transfer time**. 304 is only appropriate for **conditional GET/HEAD** under cache conditions, not as a general notification that a business record “has not changed”.

For integration APIs, clients should control automatic redirection, especially when **Location** points to a different host. Do not blindly forward **Authorization** or sensitive data to untrusted targets. Endpoint or API version changes should also be managed explicitly, not solely through redirects.

## 5. Class 4xx — Request does not meet API conditions

**4xx** codes state that the current request cannot be fulfilled due to syntax, data, authentication, authorization, limits, or resource state. The client typically must **change something** before resending; immediately resending the exact same request rarely helps.

| Code | Meaning | Use case |
| --- | --- | --- |
| **400 Bad Request** | Malformed request syntax or invalid input-level request | Malformed JSON, missing required query parameter |
| **401 Unauthorized** | Request lacks valid authentication credentials | Missing token, invalid token; usually accompanied by **WWW-Authenticate** |
| **403 Forbidden** | Server understood the request but refuses to authorize it | Authenticated account lacks sufficient permissions |
| **404 Not Found** | Resource not found or server refuses to disclose existence | GET on nonexistent resource; can be used to hide restricted resources |
| **405 Method Not Allowed** | Method is known but not supported on this resource | PUT to a GET-only endpoint; must include **Allow** header |
| **408 Request Timeout** | Server did not receive the complete request within its wait time | Client sends request too slowly or connection stalls |
| **409 Conflict** | Request conflicts with the current state of the resource | Creating a record with duplicate business key; invalid state transition |
| **410 Gone** | Resource previously existed and is no longer available | Endpoint/resource intentionally removed |
| **412 Precondition Failed** | Precondition given in the request evaluated to false | **If-Match** does not match ETag on update |
| **413 Content Too Large** | Request content exceeds server-accepted limits | Upload exceeds maximum size |
| **415 Unsupported Media Type** | Request content format is not supported | Sending XML to a JSON-only endpoint |
| **422 Unprocessable Content** | Syntax and content type are valid, but content cannot be processed semantically | Negative quantity, end date before start date |
| **429 Too Many Requests** | Caller exceeded rate limit | API rate limiting; may include **Retry-After** |

### Distinguishing commonly confused codes

**400 and 422:** When JSON has syntax errors, **400** is appropriate. When JSON is parseable but fields violate validation rules, **422** is often clearer. APIs may standardize on 400 for both; what matters is consistency and documenting the cause in the contract.

**401 and 403:** **401** relates to **authentication**; despite the English name “Unauthorized”, it signals the client needs valid authentication credentials. **403** relates to **refusing permission**; re-authenticating will not necessarily resolve it. When returning 401, the server must provide **WWW-Authenticate** for the applicable authentication scheme.

**404 and 410:** **404** does not confirm whether a resource ever existed or will exist in the future. **410** explicitly states the resource is no longer available, typically when the server knows the removal is permanent.

**409 and 412:** **409** fits general business state conflicts. **412** fits when a **client-supplied HTTP precondition** (such as **If-Match**) fails. Using 412 with ETag helps prevent overwriting another system's changes.

**429 and 503:** **429** is a request rate limit applied to the caller; **503** means the service is temporarily unavailable. Both may provide **Retry-After**, but operational causes and remediation messages differ.

### Structured error example

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req-8f13

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Order validation failed",
  "status": 422,
  "detail": "Quantity must be greater than zero.",
  "instance": "/orders/requests/req-8f13"
}
~~~

This is an example of the **Problem Details for HTTP APIs** representation (RFC 9457). The **type** field identifies the error type, **title** provides a short summary, **detail** explains the situation, **status** reflects the response code, and **instance** identifies the specific occurrence. **X-Request-ID** is an implementation convention header useful for log correlation, not a mandatory HTTP header. Avoid exposing stack traces, tokens, or sensitive data in error responses returned to clients.

## 6. Class 5xx — Server or backend failed to complete the request

**5xx** codes indicate that the server, gateway, or proxy encountered an error while fulfilling a potentially valid request. In integrated systems, it is important to distinguish application errors from inter-service communication errors.

| Code | Meaning | Example |
| --- | --- | --- |
| **500 Internal Server Error** | Server encountered an unexpected condition it could not handle | Logic bug, unhandled exception |
| **501 Not Implemented** | Server does not support the functionality required to fulfill the request | Unsupported HTTP method or required capability |
| **502 Bad Gateway** | Gateway/proxy received an invalid response from upstream | API gateway received a protocol-invalid response from downstream service |
| **503 Service Unavailable** | Service is temporarily unable to handle requests | Maintenance, overload, resource exhaustion; may include **Retry-After** |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely response from upstream | Downstream service responded too slowly |

### Useful operational distinctions

- **500** typically indicates a general server processing error; check logs/traces and fix the root cause.
- **502** means a component acting as a gateway/proxy received an invalid upstream response; **504** means the gateway/proxy **waited too long for upstream**.
- **503** suggests a temporary condition; **Retry-After** may indicate a suggested wait time.
- **405** is a method not allowed **on the target resource**; **501** is when the server **does not implement** the functionality needed to fulfill the request.
- **408** describes the server not receiving the complete request from the client in time; **504** describes a gateway/proxy timing out waiting for an upstream response.

Example:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Please retry later."
}
~~~

In this example, **Retry-After: 30** suggests waiting **30 seconds** before retrying. This header may also contain an HTTP-date timestamp. Clients must respect retry limits, timeouts, and API policies.

## 7. Pairing status codes with response headers and body

A number alone is not enough for a clear communication contract. Status, headers, and body must be **consistent**.

| Component | Question it answers | Example |
| --- | --- | --- |
| **Status code** | What kind of outcome did the request have? | **201**, **404**, **503** |
| **Content-Type** | What format is the body using? | **application/json**, **application/problem+json** |
| **Location** | Where is the new resource or redirect target? | **/orders/743**, URL of new endpoint |
| **Cache-Control** | How may the response be cached? | **private, max-age=60**, **no-store** |
| **ETag**, **Last-Modified** | Version/characteristics for conditional checks and caching | **ETag: "catalog-v12"** |
| **Vary** | Which request headers change the representation for cache differentiation? | **Vary: Accept-Language** |
| **WWW-Authenticate** | Which authentication scheme must the client apply? | Bearer challenge in a **401** response |
| **Allow** | Which methods are allowed on the resource? | **Allow: GET, HEAD** in **405** |
| **Retry-After** | When should a retry be attempted if appropriate? | **30** seconds for **429/503** |
| **Request/correlation ID** | Correlating a request across logs and systems | **X-Request-ID** by internal convention |

When designing an API, avoid common contradictions:

1. Returning **200 OK** with body **{"success": false, "error": "..."}** for a failed request: clients, monitoring, and gateways will misinterpret the HTTP outcome.
2. Returning **204 No Content** while still sending a JSON body: violates empty-response semantics.
3. Returning **201 Created** without clearly indicating how the client identifies the created resource: makes integration flows hard to continue.
4. Returning **202 Accepted** with no way to check progress or final outcome: the client cannot tell whether the task succeeded or failed.
5. Returning **429** or **503** where all clients retry simultaneously and indefinitely: can overload the system further.

**The body may be absent** even when a request succeeds. With **HEAD**, **204**, and **304**, clients must obey the no-response-body rule. Conversely, for many **4xx/5xx** errors, a structured body helps developers and automated systems determine the cause and remediation.

## 8. Choosing status codes by integration scenario

Suppose we are building an orders API for a sales and warehouse system. The same endpoint can return different codes:

| Scenario | Appropriate response | Meaning to the calling system |
| --- | --- | --- |
| GET an existing order | **200 OK** with data | Display/process the order |
| POST creating an order completes | **201 Created** and **Location** | Store order ID/URI |
| POST requesting asynchronous inventory sync | **202 Accepted** and task URI | Track progress |
| DELETE order succeeds, no data returned | **204 No Content** | Do not parse body |
| GET a nonexistent order | **404 Not Found** | Check ID or deletion flow |
| POST missing required field | **400 Bad Request** | Supply missing input |
| POST syntactically valid data with negative quantity | **422 Unprocessable Content** | Fix business data |
| PUT with stale ETag in **If-Match** | **412 Precondition Failed** | Re-read version before updating |
| Exceeding allowed call rate | **429 Too Many Requests** | Throttle down, respect limits |
| Gateway waits too long for warehouse service | **504 Gateway Timeout** | Verify outcome before retrying if there are side effects |

A practical selection approach:

1. **Determine whether the request is valid and permitted.** If not, pick a specific **4xx** based on the cause.
2. **If the request succeeded, determine the level of completion.** Return **201** when resource creation finished, **202** when only accepted for processing, **204** when there is no body, **200** when returning a normal result.
3. **If the client should access another location or use cache**, consider **3xx** and provide the relevant metadata.
4. **If the server/gateway encountered an error**, select a **5xx** reflecting the error type while logging and tracking the cause in operations.

## 9. How status codes affect security, reliability, and performance

### Security

**401/403** help clients distinguish authentication from authorization and design proper access flows. In some cases, an API may return **404** to avoid disclosing resources belonging to others. Error bodies should not include sensitive data, internal database table names, or stack traces. When using **3xx**, follow redirects only to trusted destinations and control credential forwarding.

### Reliability

Not every **5xx** is safe to retry immediately. For **GET** or idempotent operations, bounded retries with **exponential backoff** and **jitter** can be used for transient failures. For **POST order creation/payment**, if a timeout occurs or **502/504** is received, the backend server **may have already succeeded** even though the client did not see the result; blind retries risk creating duplicate transactions.

The API should define an **idempotency key** for critical create/transaction operations when deduplication is needed, and the client should query transaction status before retrying. Configure appropriate timeouts, maximum retry counts, and respect **Retry-After** when provided by the server. **4xx** codes such as **400/401/403/422** usually require fixing the request or access permissions, not infinite auto-retries; **429** is a common exception because retrying after throttling down is appropriate.

### Performance and observability

**ETag + 304** saves bandwidth; **206** is useful for partial downloads; **202** enables long-running tasks without holding synchronous HTTP connections open too long. Track **2xx/4xx/5xx** ratios, latency, and specific error codes per endpoint. A spike in **429** often suggests traffic limits; **502/504** may indicate upstream errors or latency; **500** requires server-side investigation. Use correlation IDs to trace a multi-service integration flow.

## 10. Pre-publication API contract checklist

- Each operation has a **specific** list of success and error codes along with the conditions that trigger them.
- **201** provides a way to identify the created resource; **202** provides a way to track the final outcome; **204** has no body.
- Each **4xx/5xx** error has a consistent response template, clear enough reason for client handling, and leaks no sensitive data.
- Specialized headers are documented: **Location**, **WWW-Authenticate**, **Allow**, **Retry-After**, **ETag**, **Cache-Control**.
- Clients distinguish errors requiring request fixes from retryable errors; retry limits and duplicate-prevention mechanisms are in place.
- Documentation, examples, and tests reflect actual statuses instead of wrapping every outcome in **200 OK**.

## 11. Self-check questions

1. An API receives a report generation request, puts it into a queue, and returns immediately. Should you choose **201**, **202**, or **204**? Why?
2. A client has the catalog's ETag; the server confirms the content has not changed. Which status saves data transfer?
3. How do an expired token and an account lacking permission to read a resource differ between **401** and **403**?
4. A gateway waits on the inventory system beyond its timeout: is **408**, **502**, or **504** most appropriate?
5. After a payment POST times out, why shouldn't you retry immediately without deduplication or a status check?

**Answer hints:** (1) **202** because it has not completed; (2) **304** with a valid conditional GET; (3) **401** is an authentication issue, **403** is a permission refusal; (4) **504**; (5) the initial request may have already created the transaction even though the response was lost.

---

**Takeaway:** Read HTTP codes by **class** to orient handling, then read the **specific code** to understand the exact outcome. A well-designed integration API coordinates **status code + headers + body** into a clear contract, enabling clients to handle responses properly, retry safely, observe errors, and optimize data transfer.