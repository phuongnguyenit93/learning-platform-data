# Response Structure with Status Code, Headers, and Body

## 1. Why Must We Understand HTTP Response Structure?

In an integration API, the client sends a request to read or modify a resource. The server (or an intermediary such as an API gateway) sends an **HTTP response** to communicate the protocol-level processing outcome, provide metadata, and, when appropriate, carry data or error details.

For example, a sales application calls:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>
```

The server may respond with:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:30:00 GMT
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "order-1042-v7"
X-Request-ID: req-8fa2

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "currency": "VND"
}
```

Breaking down the illustrative response:

```text
HTTP/1.1 200 OK                  <- status line (HTTP/1.1)
Content-Type: application/json  <- header
ETag: "order-1042-v7"           <- header
X-Request-ID: req-8fa2          <- header
                                  <- blank line ending the header section
{"id":"ORD-1042", ...}         <- body (content)
```

The three core components commonly taught are **status code, headers, and body**. The status code classifies the communication result; headers convey information accompanying the response/content; the body contains a resource representation or error details **if that response type permits one and actually has content**.

This is foundational to `INTEGRATION_API_FUNDAMENTALS`: an API is a **communication contract between systems**. The client does not only need to know which JSON is returned; it must also know when it receives `200`, `201`, `404`, or `429`, how to interpret headers, and how to handle responses without a body. These choices affect security, reliability, performance, and compatibility.

## 2. How Do Responses Differ Across HTTP/1.1 and HTTP/2/3?

### 2.1. HTTP/1.1: Status Line, Header Section, Blank Line, and Body

HTTP/1.1 message structure is commonly illustrated as:

```text
HTTP-version SP status-code SP [reason-phrase] CRLF
field-name: field-value CRLF
field-name: field-value CRLF
...
CRLF
[message body if permitted]
```

In the example `HTTP/1.1 200 OK`:

- `HTTP/1.1` is the protocol version on the connection.
- `200` is the three-digit **status code**.
- `OK` is the **reason phrase** for human readers; do not use it as a programmatic switch key because reason phrases can vary or be empty.
- The header section consists of `Name: value` fields; a blank line terminates the header section.
- The body, when present, follows the header section; how body boundaries are determined depends on HTTP framing rules.

HTTP field names are **case-insensitive** semantically (`content-type` equals `Content-Type`). Each field's value has its own semantics; do not assume values are also case-insensitive. An HTTP client should use a standard parser rather than manually splitting raw responses on `\r\n\r\n` for every case.

### 2.2. HTTP/2 and HTTP/3: No Text Status Line

HTTP/2 and HTTP/3 preserve status, header, and content semantics. However, they transmit HTTP using **frames/streams and encoded header formats** instead of HTTP/1.1's text status line. Conceptual example of the fields:

```text
:status: 200
content-type: application/json
etag: "order-1042-v7"

[DATA containing the representation if any]
```

`:status` is a **pseudo-header field** carrying the status code, not a regular application header. Field names in HTTP/2 and HTTP/3 are represented in lowercase per protocol rules. HTTP/2 typically runs over TLS/TCP; HTTP/3 uses QUIC over UDP with TLS integrated into QUIC.

**API Design Lesson:** Contracts should not depend on the `OK` reason phrase or how many frames/packets a response is split into. Clients should rely on **status codes, header fields, and representations** according to HTTP rules.

## 3. Status Code: What Does the Protocol-Level Response Say?

An HTTP status code is a three-digit number. The first digit identifies the **status class**; specific codes have semantics defined in HTTP or related specifications.

| Class | General Meaning | Example Codes | How the Client Should Reason |
| --- | --- | --- | --- |
| **1xx – Informational** | Interim information; a final response will follow. | `100 Continue`, `103 Early Hints` | Do not treat as the final result of the request. |
| **2xx – Successful** | The request was received, understood, and accepted according to the code's semantics. | `200`, `201`, `202`, `204`, `206` | Read the specific code: was content returned, a resource created, or processing merely accepted? |
| **3xx – Redirection** | Further action or use of an appropriate stored representation is needed. | `301`, `302`, `303`, `304`, `307`, `308` | Not every 3xx means going to another URL; `304` relates to caching. |
| **4xx – Client Error** | The request cannot be fulfilled under current conditions, usually related to the caller's side. | `400`, `401`, `403`, `404`, `409`, `422`, `429` | Distinguish input errors, auth, permissions, conflicts, and rate limits. |
| **5xx – Server Error** | The HTTP component could not fulfill the request due to server/upstream conditions. | `500`, `502`, `503`, `504` | Consider recovery, retries, and whether the request may have caused side effects. |

Do not conclude that all `2xx` codes have identical behavior or that every `4xx` can be fixed by changing the body. For example, `429` may require slowing down, whereas `403` usually requires adjusting permissions. An HTTP status may be generated by a **gateway, proxy, cache, or application**; always distinguish the source of the response when diagnosing.

### 3.1. Common Success Status Codes

| Status | Key Semantics | API Contract Example |
| --- | --- | --- |
| `200 OK` | Request succeeded; for GET, typically contains the resource representation. | `GET /orders/ORD-1042` returns order JSON. |
| `201 Created` | Request succeeded and created one or more new resources. | `POST /orders` creates an order; `Location` can point to the primary created resource URI. |
| `202 Accepted` | Request has been accepted for processing, **not yet completed**, and might ultimately not be carried out. | `POST /report-jobs` returns an ID to check progress. |
| `204 No Content` | Request succeeded and there is **no content** in the response. | `DELETE /orders/ORD-1042` succeeds, returns no JSON. |
| `206 Partial Content` | Delivers part of a representation in response to a valid range request. | File download with `Range` and `Content-Range`. |

Choosing between `200`, `201`, `202`, and `204` must match the **actual outcome** of the operation. For example, `202` must not be interpreted by the client as "report export is done"; `204` has no body to parse.

### 3.2. Redirect Codes and Their Connection to Caching

| Status | Things to Know |
| --- | --- |
| `301 Moved Permanently` | Target has changed permanently; consider caching and historical client method-rewriting behavior. |
| `302 Found` | Temporary redirect; historical method-changing behavior in some clients during redirects may differ from expectations. |
| `303 See Other` | Directs the client to use another request, typically GET, to retrieve a different resource to view the result. |
| `307 Temporary Redirect` | Temporary redirect that **preserves the method** when automatically following redirects. |
| `308 Permanent Redirect` | Permanent redirect that **preserves the method**. |
| `304 Not Modified` | Confirms a cached representation may be used for a conditional request; **has no response body**. |

For APIs carrying `Authorization` or `POST` with sensitive data, do not automatically follow redirects to unfamiliar hosts: enforce policies checking scheme, authority, forwarding of auth headers, and HTTP client method semantics.

### 3.3. Common Error Codes in Integration

| Status | Meaning and Handling Hint |
| --- | --- |
| `400 Bad Request` | Request has syntax issues or unmet conditions preventing processing; publish enough details for the client to fix it. |
| `401 Unauthorized` | Request lacks valid authentication credentials; the server typically returns a `WWW-Authenticate` challenge per HTTP. |
| `403 Forbidden` | Server understands the request but refuses to authorize it; do not assume retrying with the same credentials will succeed. |
| `404 Not Found` | Resource not found, or server chooses not to disclose its existence. |
| `405 Method Not Allowed` | Method is not allowed on the resource; response **must include** `Allow` listing supported methods per HTTP rules. |
| `409 Conflict` | Conflict with the current state of the resource or workflow. |
| `412 Precondition Failed` | An HTTP precondition such as `If-Match` failed; useful for version-controlled updates. |
| `415 Unsupported Media Type` | Request content format is not supported. |
| `422 Unprocessable Content` | Syntax and media type are understood, but the inner instructions cannot be processed semantically. |
| `429 Too Many Requests` | Exceeded policy rate limit; may include `Retry-After` or quota details. |
| `500 Internal Server Error` | Server error that cannot be represented as a successful response. |
| `502 Bad Gateway` | Gateway/proxy received an invalid response from upstream. |
| `503 Service Unavailable` | Temporarily unable to handle the request, e.g., overload or maintenance. |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely response from upstream. |

**A network timeout error in a client library does not necessarily have an HTTP status.** When a client fails at DNS/TCP/TLS or the connection drops before receiving a response, there is usually only an exception. Distinguish this from `504`: `504` is an **actual HTTP response** from a gateway.

## 4. Headers: Response Metadata and How to Interpret the Body

HTTP response headers are a set of **field name–value pairs** defining metadata accompanying the response. Some fields describe the content, while others control caching/conditional requests, authentication, redirection, or client behavior.

| Header | Example | Role in the Contract |
| --- | --- | --- |
| `Content-Type` | `application/json` | Media type of the representation; tells the client how to decode content. |
| `Content-Length` | `178` | Size of the transmitted content in bytes (when valid and used). |
| `Content-Encoding` | `gzip` | Representation has been encoded/compressed at the content layer; client must decode accordingly. |
| `Content-Language` | `vi` | Target language of the representation when meaningful. |
| `Cache-Control` | `private, max-age=30` | Caching policy for the response. |
| `ETag` | `"order-1042-v7"` | Validator representing a specific version of a representation. |
| `Last-Modified` | `Fri, 27 Nov 2026 09:30:00 GMT` | Timestamp of representation modification, usable in conditional requests where appropriate. |
| `Vary` | `Accept-Language` | Tells caches which request fields affect representation selection. |
| `Location` | `/v1/orders/ORD-1042` | URI related to resource creation or redirection depending on status. |
| `Retry-After` | `15` | Suggested wait time before retrying in the context of the status. |
| `WWW-Authenticate` | `Bearer realm="orders"` | Authentication challenge, typically paired with `401`. |
| `Allow` | `GET, HEAD, OPTIONS` | Accepted methods for the resource, required with `405`. |
| `Date` | `Fri, 27 Nov 2026 09:30:00 GMT` | HTTP message generation timestamp, useful when calculating cache age. |
| `X-Request-ID` | `req-8fa2` | Correlation/tracing per application convention; **not a mandatory HTTP standard field**. |

Additional headers may relate to security, CORS, content negotiation, and cookies. Do not lump all headers together as "info about the JSON": some headers control **protocol behavior**, and some only have meaning with specific status codes.

### 4.1. Content-Type and Actual Content Must Match

Example returning JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-1042","total":125000}
```

Example returning a PDF document:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-1042.pdf"

[bytes of the PDF file]
```

The body can be JSON, text, HTML, PDF, images, binary data, or another representation. **Do not assume every HTTP response is JSON.** An integration client should check `Content-Type` appropriately before parsing and handle content encoding properly.

`Accept: application/json` in the **request** expresses the client's preference; `Content-Type: application/json` in the **response** is the server's declaration of the content type being returned. If no selected representation satisfies `Accept`, the server may return `406 Not Acceptable`, depending on service policy. A request's `Content-Type` when sending data serves a different role: it tells the server the media type of the **request body**.

### 4.2. Content-Encoding Differs from Transfer-Encoding

Suppose an API sends compressed JSON content:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip-compressed JSON bytes]
```

`Content-Encoding: gzip` is a coding applied to the representation; the client must decompress it before reading JSON. `Transfer-Encoding: chunked` in HTTP/1.1 is a way of **framing the message transmission**, not a JSON format or compression choice. HTTP/2 and HTTP/3 use frames/streams and do not use HTTP/1.1's `Transfer-Encoding: chunked`.

Do not casually send both `Content-Length` and `Transfer-Encoding` in HTTP/1.1; inconsistent framing interpretations between proxies and backends can cause protocol bugs, including request smuggling vulnerabilities. Let standard HTTP stacks handle message framing.

### 4.3. Headers May Be Absent or Repeated Under Specific Rules

Not every response includes `Content-Type`, `Content-Length`, `ETag`, or `Date`; rules vary by status, transport, and response originator. Some fields may be combined as lists, but **not every header can be merged arbitrarily**. For example, `Set-Cookie` follows special rules; use the header access APIs provided by your library rather than concatenating strings manually.

Clients must treat header names case-insensitively and follow each field's format. The `Location` header can be a relative URI; to use it, resolve it properly against the request's base URI.

## 5. Body: Data, Errors, and the Difference Between No Body and an Empty Body

The response body, when present, can contain a resource representation, status details, or an error document. **The meaning of the body is defined by the API contract and media type.**

### 5.1. Successful Response with JSON

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-1042",
  "status": "paid",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ],
  "total": 125000,
  "currency": "VND"
}
```

The JSON payload is merely **a representation**, not the HTTP status. The value `status: "paid"` is the **business status of the order**; it is not synonymous with HTTP status `200`. You can `GET` a running job successfully and receive `HTTP 200` with body `{"status":"processing"}`.

### 5.2. Structured Error Responses

An API may adopt [Problem Details for HTTP APIs (RFC 9457)](https://www.rfc-editor.org/rfc/rfc9457) to standardize error formatting:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Order state does not allow operation",
  "status": 409,
  "detail": "The order is already paid and cannot be cancelled via this operation.",
  "instance": "/v1/order-operations/OP-239",
  "code": "ORDER_STATE_CONFLICT"
}
```

In this example, `type` is a URI identifying the problem type, `title` is a short summary, `status` is the advisory HTTP status code inside the body, `detail` helps users understand the error, `instance` identifies the specific occurrence, and `code` is an **API-defined extension field**. `instance` does not have to be a dereferenceable endpoint, and the example URIs are illustrative only.

When handling responses, prioritize the **actual HTTP status** of the response. Do not rely solely on the JSON `status` field if it conflicts with the HTTP status, as proxies/caches/gateways can alter responses; a mismatch is a contract bug to investigate.

Do not return stack traces, SQL queries, access tokens, or sensitive internal details in `detail`. Use stable error codes (`code` or `type`) for application logic; `detail` may be localized or reworded, so do not parse prose strings to make retry decisions.

### 5.3. Cases Without a Response Body

Certain responses **must not contain message content** per HTTP semantics; clients should not attempt to parse JSON in these cases:

| Situation | What the Client Should Do |
| --- | --- |
| **Any `1xx` response** | Interim informational response; no content, continue waiting for the final response per the protocol. |
| **`204 No Content`** | Success, no content; inspect status and relevant headers. |
| **`304 Not Modified`** | No content; use the cached representation per HTTP rules. |
| **Response to a `HEAD` request** | No message content, even if headers describe the content of an equivalent `GET`. |
| **`205 Reset Content`** | Must not generate content; server suggests the user agent reset the input view, if applicable. |

Distinguish **no body** from a body containing JSON `null`, `{}`, or `[]`. These are distinct cases with valid content:

```text
HTTP 204 + no body           -> no representation sent
HTTP 200 + []                -> empty JSON array present
HTTP 200 + {}                -> empty JSON object present
HTTP 200 + null              -> JSON literal null present
```

An endpoint returning an empty list should usually stay consistent with the collection contract (`200` + `[]` if defined by the API) rather than switching to `204`, which forces clients to add special parsing branches. Still, there is no single mandatory rule for all APIs; **consistency and clear documentation** are what matter.

## 6. Choosing Codes, Headers, and Bodies for Common Operations

### 6.1. Reading a Resource: 200 OK

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1042-v7"

{"id":"ORD-1042","status":"paid"}
```

The client receives the representation and may store `ETag` for conditional GETs or update concurrency checks, if permitted by the API and cache policy.

### 6.2. Creating a Resource: 201 Created and Location

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"externalOrderId":"EXT-1042","items":[{"sku":"SKU-01","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-1042
Content-Type: application/json

{"id":"ORD-1042","status":"created"}
```

`Location` helps the consumer locate the newly created resource URI. Its value can be relative and is resolved against the appropriate URI; do not assume it is unconditionally accessible without credentials. A `201` may or may not have a body describing the new resource; publish the contract clearly.

### 6.3. Accepting Long-Running Processing: 202 Accepted

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Content-Type: application/json

{"period":"2026-10"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-817
Content-Type: application/json
Retry-After: 5

{"jobId":"JOB-817","status":"queued"}
```

In this design, `Location` points to the status-tracking resource and `Retry-After` is a service convention hint to avoid polling too fast. `202` **does not guarantee the job will succeed**. The client needs to call `GET /v1/report-jobs/JOB-817` and read the business status defined in the body.

### 6.4. Completing Without Content: 204 No Content

```http
DELETE /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
```

```http
HTTP/1.1 204 No Content
Date: Fri, 27 Nov 2026 09:30:00 GMT
```

Clients should rely on the status code and **not unconditionally call `response.json()`** on a `204` response. Whether resource deletion is actually permitted, uses soft or hard delete, and whether a repeated request returns `204` or `404` are contract details that need to be decided.

## 7. Cache-Control, ETag, 304, and Conditional Requests

HTTP supports caching to reduce latency and system load. Status, headers, and body together shape how caching works. Notably, the same API may return a full `200` or a bodyless `304` depending on the client's preconditions.

### 7.1. Basic Cache-Control Directives

| Directive | Key Meaning to Remember |
| --- | --- |
| `no-store` | Caches must not store any part of the request/response under this directive. |
| `no-cache` | Can be stored, but **must be revalidated** with the origin before reuse in the relevant context; does not mean "do not store". |
| `private` | Intended for private caches only; shared caches must not store it per directive rules. |
| `public` | Allows certain shared caches to store it per HTTP rules; does not mean every response is cached indefinitely. |
| `max-age=60` | Response may be considered fresh for up to 60 seconds under HTTP caching algorithms. |
| `must-revalidate` | Once stale, must not be reused without successful revalidation per the rules. |

**Do not indiscriminately cache sensitive data or user-specific data.** `Cache-Control: private` may suit some per-user responses, but it is only part of a data protection policy; `no-store` is needed when content must not be retained in caches. The `Vary` header governs how stored representations are selected by request fields and is required when a cache holds multiple variants.

### 7.2. ETag and 304 Not Modified

First, the client fetches the resource:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1042-v7"
Cache-Control: private, max-age=0

{"id":"ORD-1042","status":"paid"}
```

Later, the client checks if anything changed:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
If-None-Match: "order-1042-v7"
```

If the validator still matches the selected representation and the GET condition allows returning `304`, the server may reply:

```http
HTTP/1.1 304 Not Modified
ETag: "order-1042-v7"
Cache-Control: private, max-age=30
```

`304` **sends no new JSON**. The client/cache can reuse the stored representation after updating metadata per HTTP rules. If the content has changed, the response is typically `200 OK` with the new representation and new validator.

`ETag` is an **opaque validator**: clients should not infer business meaning from the ETag string structure. There are **strong** ETags (`"v7"`) and **weak** ETags (`W/"v7"`); their comparison scopes differ. Updates using `If-Match` typically rely on strong comparison to avoid overwriting concurrent changes.

### 7.3. If-Match and Preventing Lost Updates

Two users edit an order status concurrently. If the second sends stale data after the first, the update can unintentionally overwrite the first change. An API can support optimistic concurrency:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
If-Match: "order-1042-v7"
Content-Type: application/merge-patch+json

{"note":"Priority delivery"}
```

If the current representation has moved to a different version, the server can return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/version-conflict",
  "title": "Resource has changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION"
}
```

`If-Match` helps detect stale versions, **not replace** authorization rules or business state checks. `409 Conflict` may also appear for other business conflicts; do not conflate `409` and `412`.

## 8. Authentication, Authorization, Rate Limits, and Special Headers

### 8.1. Authentication Errors Must Be Distinguished from Authorization Denials

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/unauthorized",
  "title": "Valid authentication required",
  "status": 401
}
```

If the client is authenticated but lacks sufficient permissions, the response may be `403 Forbidden`:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"title":"Insufficient permission to access order","status":403}
```

Under HTTP, `401` normally requires an appropriate `WWW-Authenticate` challenge. Choosing to hide a resource's existence with `404` in certain cases can be valid, but the contract must be designed consistently and avoid leaking data via differences in body/metadata.

### 8.2. 429, 503, and Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Rate limit exceeded","status":429}
```

`Retry-After` can be a **number of seconds** (`30`) or an **HTTP-date**; it is a hint for when the client may try again, not a guarantee that the next request will succeed. A `503` response may also include `Retry-After` when a service is temporarily unavailable.

Clients should use **bounded retries, backoff, jitter, and an overall deadline**. In particular, for a `POST` with side effects, do not assume "429 or 503 means retrying endlessly is safe": check the idempotency contract and whether a prior request might already have been processed.

### 8.3. CORS and Browsers

APIs called from browsers may include CORS headers, for example:

```http
Access-Control-Allow-Origin: https://app.shop.example
Vary: Origin
```

CORS is a mechanism enforced by **browsers** to control JavaScript access to cross-origin responses; it does not replace server-side authentication or authorization. Backend-to-backend HTTP clients are generally not restricted by browser CORS. For responses carrying private data or credentials, configure origins, credentials, and caching strictly; do not use `*` indiscriminately.

## 9. Responses Across Gateways, Proxies, and Caches

A response is not necessarily generated directly by the business application:

```mermaid
sequenceDiagram
    participant C as API Client
    participant G as API Gateway / Cache
    participant S as Order Service
    C->>G: GET /v1/orders/ORD-1042
    alt Cache has valid representation
        G-->>C: 200 from cache + headers/body
    else Cache miss or needs revalidation
        G->>S: Forward GET / conditional GET
        S-->>G: 200 / 304 / 4xx / 5xx
        G-->>C: Corresponding response per policy
    end
```

A gateway can reject a request for missing auth, rate limit exceeded, or upstream unavailability. Therefore:

- `401` or `429` may be generated by the gateway **before** the request reaches the service.
- `502`/`504` may reflect an upstream error observed by the gateway, rather than JSON error output produced by the service's controller.
- Caches may return stored representations; `Age`, `Cache-Control`, `Vary`, `ETag`, and validators help explain data origin and freshness.
- Headers may be added, stripped, or normalized by proxies; policies must be aligned across every layer.

An API should not require clients to inspect only a custom `message` field in JSON to identify errors, because a gateway may return a different response. Clients should handle **status + Content-Type + body if any**, and have a safe fallback when an error body does not match the expected schema.

### 9.1. Why Are Correlation IDs Needed?

A conventional header like `X-Request-ID: req-8fa2` or trace context helps operations teams correlate a client request across gateways and backends. The name `X-Request-ID` is **not a mandatory HTTP standard**; systems should publish usage conventions and validate input when clients can supply their own IDs.

Keep IDs for investigation, but **do not return stack traces, access tokens, connection strings, or internal table names** in responses. Callers should receive only the information needed to understand and handle the error.

## 10. API Design: Status, Headers, and Body Must Align into One Contract

Good API documentation describes **every response scenario**, not just a single JSON happy path.

Example endpoint:

```text
GET /v1/orders/{orderId}
Accept: application/json
Authorization: Bearer <access-token>
```

| Scenario | Status | Notable Headers | Contract Body |
| --- | --- | --- | --- |
| Authorized to read, order found | `200` | `Content-Type: application/json`, `ETag` if supported | Order JSON matching schema. |
| Cached version unchanged | `304` | `ETag`, appropriate cache metadata | **No body**. |
| Missing credentials | `401` | `WWW-Authenticate` | Problem Details if published by API. |
| Insufficient permission | `403` | Appropriate security/cache headers | Permission error, avoiding data disclosure. |
| Not found | `404` | `Content-Type: application/problem+json` if body present | Stable error code. |
| Too many requests | `429` | `Retry-After` when present | Rate limit details and retry guidance. |
| Service temporarily unavailable | `503` | `Retry-After` when appropriate | Infrastructure error without leaking internal details. |

In addition to the table above, publish path/query parameters, security, data structures, pagination, size limits, timeouts, and version compatibility rules.

### 10.1. How Does OpenAPI Describe Responses?

Abbreviated, illustrative OpenAPI 3.1 snippet:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders/{orderId}:
    get:
      summary: Read order details
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order exists and caller is authorized
          headers:
            ETag:
              description: Representation validator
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
        "304":
          description: Representation unchanged, no response body
        "401":
          description: Valid authentication required
        "404":
          description: Order not found
          content:
            application/problem+json:
              schema:
                type: object
                required: [title]
                properties:
                  title:
                    type: string
                  status:
                    type: integer
```

This is a minimal description; a production API needs to declare **security schemes**, error examples, other status cases, and critical business preconditions. Notice that OpenAPI distinguishes `responses["200"].content` from **header schemas**, and distinguishes `304` as having no content.

## 11. Writing an HTTP Client That Reads Responses Safely

JavaScript `fetch` example illustrating a client calling an API. The code separates connection errors, bodyless status codes, and body parsing by `Content-Type`:

```javascript
async function fetchOrder(orderId, token) {
  const base = new URL("https://api.shop.example/v1/");
  const url = new URL(`orders/${encodeURIComponent(orderId)}`, base);

  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${token}`
      },
      signal: AbortSignal.timeout(8000)
    });
  } catch (error) {
    // DNS, TCP, TLS, timeout, or other network errors:
    // usually there is no HTTP response/status to read.
    throw new Error("No HTTP response received", { cause: error });
  }

  const requestId = response.headers.get("X-Request-ID");
  const type = response.headers.get("Content-Type") ?? "";
  const noBody = response.status === 204 ||
    response.status === 205 ||
    response.status === 304;

  let data = null;
  if (!noBody) {
    if (type.toLowerCase().includes("application/json") ||
        type.toLowerCase().includes("application/problem+json")) {
      data = await response.json();
    } else {
      // Bounded fallback: avoid logging entire sensitive content.
      data = await response.text();
    }
  }

  if (!response.ok) {
    // fetch does not automatically throw on HTTP 4xx/5xx.
    const problemCode = typeof data === "object" && data !== null
      ? data.code ?? data.type
      : undefined;
    throw new Error(
      `HTTP ${response.status} - ${problemCode ?? "request failed"} - ${requestId ?? "no-request-id"}`
    );
  }

  return data;
}
```

This is an **illustrative snippet** for learning response branching. In production, add schema validation, body size limits, token protection, handling for empty payloads or error JSON, recognizing `application/*+json` when used by the API, semantic retries, and support for your target JavaScript runtime. For `HEAD`, **do not parse a body** even though status may be `200`; in this example the method is fixed to GET.

One key point: `fetch()` resolves normally to a `Response` when the HTTP server returns `404` or `500`; `response.ok` indicates whether the status is in `2xx`, **not whether business conditions inside the JSON succeeded**. Conversely, network errors or aborts reject the promise, often without an HTTP status.

### 11.1. A Body Does Not Automatically Guarantee Schema Conformance

If an API returns `Content-Type: application/json` and the client parses JSON successfully, that **does not mean** the object satisfies the contract. `total: "125000"` (string) may violate a schema requiring an integer, `currency` may be missing, or `status` may contain an unsupported value.

Integration applications should validate essential constraints at the data boundary, adopt compatibility strategies when providers add fields or enums, and avoid breaking flows merely because prose error messages change.

## 12. Performance, Reliability, and Security of Responses

| Issue | Useful Design Decision | Risks to Manage |
| --- | --- | --- |
| Oversized response | Pagination, field filtering, compression per appropriate media type and size. | Bandwidth, memory, timeouts, mobile load. |
| Rarely changing data | `Cache-Control`, `ETag`, conditional GET. | Data leakage across users/tenants or stale data. |
| User-specific data | Strict authorization, `private`/`no-store` caching depending on sensitivity. | Shared caches serving the wrong representation. |
| Long-running task | `202` + job status and clear completion mechanism. | Clients mistaking "accepted" for "completed". |
| Transient failure | `429`/`503`, `Retry-After`, backoff, and deadlines. | Retry storms, duplicate operations without idempotency. |
| Concurrent updates | `ETag` + `If-Match` / preconditions. | Lost updates and business state conflicts. |
| Schema changes | Versioning, contract tests, change notifications. | Strict consumer parsers failing or miscalculating data. |
| Error observability | Correlation IDs and stable error codes. | Logs leaking sensitive data if bodies/headers are logged too verbosely. |

Responses may also carry context-appropriate security headers, such as `Strict-Transport-Security` when applicable with HTTPS, `X-Content-Type-Options: nosniff` to help prevent browser media-type sniffing, or `Content-Security-Policy` for HTML content. Do not copy headers blindly from a checklist: understand the client environment, protection goals, and potential compatibility impacts.

**Do not use headers to mask flawed business logic.** For example, `Cache-Control: no-store` does not make source data "real-time"; `Retry-After` does not guarantee the server will succeed right after that exact number of seconds; `ETag` does not replace authorization checks; `200` does not explain why an order was marked `paid`.

## 13. Practice Exercise: Analyzing Responses

### Scenario A: Successful Delete Request

```http
HTTP/1.1 204 No Content
X-Request-ID: req-del-1042
```

Question: Should the client invoke a JSON parser on the body? If logging for troubleshooting, what information can be stored?

### Scenario B: Cache Validation

```http
HTTP/1.1 304 Not Modified
ETag: "product-v12"
Cache-Control: public, max-age=60
```

Question: Did the server send a new JSON version of the product? Under what conditions can the client reuse the old representation?

### Scenario C: Order Creation Receives a Gateway Error

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "title": "Upstream response timed out",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT"
}
```

Question: Can we conclude the backend did not create the order? If the client automatically retries the POST, what risk arises?

### Scenario D: Modifying a Versioned Resource

A client read `ETag: "order-v5"`. Meanwhile, another party updated it to `"order-v6"`. The client sends `PATCH` with `If-Match: "order-v5"`.

Question: Which response group should the server use to signal the unmet precondition? Should it overwrite the data anyway?

### Scenario E: Checking Statements

Choose true/false and explain:

1. "`Content-Type: application/json` guarantees the body complies with all business schemas."
2. "An HTTP response can have no body; `304` is an example."
3. "`no-cache` always means do not store the response."
4. "`fetch` will throw when an HTTP server returns status `404`."
5. "`Location` can be used in `201` and `3xx`, with semantics depending on the status."
6. "Both `503` and a network timeout prove the request caused no side effects."

<details>
<summary>Suggested Answers</summary>

- **A:** Do not call a JSON parser, because `204` has no content. You can log status, timestamp, endpoint, method, and request ID (per logging policy, avoiding secrets).
- **B:** No, `304` has no body; the client/cache reuses the stored representation when validators and cache rules permit, while updating relevant metadata.
- **C:** No. The gateway did not receive the upstream response in time, but the backend may already have executed the operation. Retrying a POST without server-supported `Idempotency-Key` can create duplicate orders; look up the operation ID or reconcile.
- **D:** `412 Precondition Failed` is appropriate for an unmet `If-Match` precondition. The server must not overwrite data based on a stale version; the client should fetch the latest representation and resolve the conflict.
- **E1:** False; `Content-Type` describes the media type, whereas schema validation is a separate step. **E2:** True. **E3:** False; `no-cache` allows storage but requires revalidation before reuse where applicable. **E4:** False; `fetch` returns a `Response` with status `404` unless a network error occurs. **E5:** True. **E6:** False; `503` is an HTTP response while a timeout may have no response, and neither suffices to conclude no business side effect occurred.

</details>

## 14. Checklist When Publishing an HTTP Response Contract

Before finalizing API documentation, confirm:

1. **Status codes** accurately reflect outcomes: read/created/no-content/accepted successes; distinguishing client errors, permissions, and server errors.
2. **Headers** required per status are published (`Content-Type`, `Location`, `ETag`, `Retry-After`, `WWW-Authenticate`, `Allow`...).
3. **Bodies** are described by media type and schema, including error responses; do not assume `204`/`304`/`HEAD` have JSON.
4. **Consistency** between HTTP status and body content; a domain object's `status` field is not confused with the HTTP status.
5. **Security** across responses, caches, logs, and error details; no leakage of secrets or unauthorized data.
6. **Resilience**: when to retry, idempotency, timeouts, `Retry-After`, and how to verify whether an operation completed.
7. **Performance**: body size, pagination, compression, caching, conditional GET, and load limits.
8. **Compatibility**: whether adding/removing fields, changing types, changing statuses, or changing headers affects clients; contract tests exist to catch breaking changes.

It is the coordination of **status + headers + body + resource semantics** that produces responses safe for multi-system integration.

## 15. Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status code meanings, field semantics, content, validators, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, freshness, cache validation, and shared/private caches.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 status line, header section, framing, and message body syntax.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): response representation via pseudo-headers, frames, and streams.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json` error format.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): describing responses, headers, and content schemas in an API contract.

**Key Question to Remember:** When receiving an HTTP response, check **what the status code is saying**, **how headers instruct the client to behave**, and **whether a body is allowed, in what format, and with what meaning**. These three questions help design stable APIs and accurately diagnose integration errors.
