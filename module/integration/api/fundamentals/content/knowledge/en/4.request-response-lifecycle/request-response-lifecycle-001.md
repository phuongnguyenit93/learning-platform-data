# Components of a Request and a Response

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**. To design and use this contract properly, you first need to be able to read an HTTP request and an HTTP response: what operation the caller is requesting, what data it sends, how the receiver returns the result, and what information actually reaches the caller when an incident occurs. This is also the foundation for further discussion on errors, versioning, compatibility, security, reliability, and performance in integration.

Suppose a **sales system** needs to create a warehouse fulfillment order in a **warehouse system**. The sales side acts as the *client* sending the request; the warehouse API is the *server* receiving, processing, and sending the response. All examples below use this scenario.

## 1. Request and response are two halves of an exchange

An HTTP request describes **the action that the client wants the server to perform**. An HTTP response describes **the processing result of the request at the HTTP layer**, possibly accompanied by data or error information. HTTP operates on a request–response model; a single call may pass through multiple intermediate components before a final response is obtained.

```text
Sales system (client)                        Warehouse system API (server)
         |                                             |
         |  Request: POST /v1/orders + JSON            |
         | ------------------------------------------> |
         |                                             | Authenticate, validate,
         |                                             | process and save order
         |  Response: 201 Created + JSON               |
         | <------------------------------------------ |
         |                                             |
```

**Distinguish two levels of results:** HTTP indicates how the request was received and processed; business logic indicates what state the order is in. For example, `201 Created` might mean the order record has been created, while the field `status: "received"` indicates the warehouse **has not necessarily completed shipping**. These two pieces of information do not replace each other.

## 2. Components of an HTTP request

In HTTP/1.1 format for readability, a request is usually presented as follows:

```http
POST /v1/orders?source=pos HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-POS-2026-00128
X-Request-Id: req-7f2a

{
  "externalOrderId": "POS-2026-00128",
  "items": [
    { "sku": "SKU-101", "quantity": 2 },
    { "sku": "SKU-205", "quantity": 1 }
  ]
}
```

This is an illustrative representation: HTTP libraries automatically add certain message-framing details, such as `Content-Length` when needed. The domain names, order codes, and tokens in the example are all fictional data.

| Component | Where it appears | Role in the API contract |
| --- | --- | --- |
| **Method** | `POST` at the beginning of the request | Indicates the intended operation on the resource. |
| **Request target** | `/v1/orders?source=pos` | Specifies the target resource and query parameters. |
| **HTTP version** | `HTTP/1.1` | Specifies how the message is represented in this example. |
| **Headers** | `Name: value` lines | Carry control, formatting, authentication, and tracking information. |
| **Blank line** | Between headers and body | Marks the end of the headers section in the HTTP/1.1 representation. |
| **Body** | The JSON block at the end of the request | Contains the business data sent for the server to process, if the operation requires it. |

### 2.1. Method: what does the client want to do?

The method carries HTTP semantics; the endpoint and API documentation must specify the exact behavior.

| Method | Typical usage | Properties to remember |
| --- | --- | --- |
| `GET` | Read order details or an order list | *Safe* (does not intentionally alter business state) and *idempotent*. |
| `POST` | Create an order or initiate an operation | Not *idempotent* by default: sending twice can create two results. |
| `PUT` | Set/replace the resource representation at a specified URI | *Idempotent* with respect to the intended effect on the resource. |
| `PATCH` | Partially update a resource | May or may not be *idempotent*, depending on the update operation and contract. |
| `DELETE` | Request deletion of a resource | *Idempotent* with respect to target state; two calls may return different statuses. |
| `HEAD` | Retrieve metadata like `GET` without receiving a response body | *Safe*, *idempotent*. |
| `OPTIONS` | Query supported communication options | *Safe*, *idempotent*; often appears in CORS exchanges. |

*Safe* means the client does not request a state change; the server may still record logs or statistics. *Idempotent* means **repeating the same request has the same intended effect as a single request**, which does not mean the responses must be identical. For example, `DELETE /v1/orders/123` might return `204` on the first call and `404` on the next if the order is already gone; the final state is still that the order no longer exists.

### 2.2. URI: which resource is the request targeting?

A full URL has the form:

```text
https://api.warehouse.example/v1/orders/ord_123?include=items
\____/   \___________________/\________________/ \___________/
scheme           host                path              query
```

- **Scheme** `https`: indicates the access mechanism, using HTTP protected by TLS.
- **Host** `api.warehouse.example`: the target host/service; in HTTP/1.1, this typically appears in the `Host` header.
- **Path** `/v1/orders/ord_123`: identifies the resource; `ord_123` can be a *path parameter*.
- **Query** `include=items`: adjusts data retrieval, filtering, pagination, sorting, etc., depending on the API contract.

A **fragment** in a URL, such as `#details`, is handled client-side and **is not sent as part of the HTTP request target**. The query string often appears in history, logs, and intermediary systems, so do not put passwords, access tokens, or secrets in the URL. Nor should you assume by default that the query should carry all the data needed to create a new resource; in the order creation example, placing JSON in the body is clearer.

### 2.3. Headers: information for both sides to understand and control the call

| Request header | Meaning | Common misconceptions to avoid |
| --- | --- | --- |
| `Host` | Identifies the target host in HTTP/1.1. | Not a user identifier. |
| `Authorization: Bearer ...` | Carries authentication credentials according to the published API mechanism. | Having a token does not automatically mean having sufficient permissions. Do not log raw tokens. |
| `Content-Type: application/json` | The data type of the **body being sent**. | Does not tell the server it must return JSON. |
| `Accept: application/json` | The representation type the client wishes to **receive back**. | Does not describe the request body format. |
| `Idempotency-Key` | Key allowing the server to recognize retries of the same operation, if the API supports it. | Not a header that automatically makes every server deduplicate requests. |
| `X-Request-Id` or `traceparent` | Supports log/tracing correlation across systems. | Conventions and propagation mechanisms must be agreed upon by both sides. |
| `If-Match` | Executes an update only when the resource version matches the ETag. | Helps prevent overwriting concurrent changes. |

Header names are case-insensitive in HTTP; for example, `Content-Type` and `content-type` refer to the same field. The server may require other headers depending on authentication policies, rate limits, or exchange formats. Custom headers such as `X-Request-Id` or `Idempotency-Key` must be explicitly specified in the contract and should not be assumed to be understood by every API.

### 2.4. Body: the data to be exchanged

For `POST /v1/orders`, the body is a JSON object with two fields:

- `externalOrderId`: the order code from the sales system for business reconciliation.
- `items`: an array of line items containing `sku` (item code) and `quantity`.

An HTTP body is a sequence of bytes; JSON is simply one common encoding. An API may also accept other representations such as form, multipart, or binary data. The contract needs to define **data types, required fields, constraints, units, and how unrecognized fields are handled**. For example, `quantity` must be a positive integer; the name `externalOrderId` does not by itself make clear whether the code is unique per store or system-wide, so the documentation must specify it.

`GET` typically carries filters in the URI and does not use a request body; a `GET` body has no universally guaranteed semantics in HTTP and may be rejected by intermediaries. Do not rely on it for general integration APIs.

## 3. Components of an HTTP response

After validating and successfully creating the order, the warehouse API may return:

```http
HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
Location: /v1/orders/ord_8472
Cache-Control: no-store
X-Request-Id: req-7f2a

{
  "id": "ord_8472",
  "externalOrderId": "POS-2026-00128",
  "status": "received",
  "items": [
    { "sku": "SKU-101", "quantity": 2 },
    { "sku": "SKU-205", "quantity": 1 }
  ]
}
```

| Component | In the example | Question answered |
| --- | --- | --- |
| **HTTP version** | `HTTP/1.1` | Under which protocol version is the message presented? |
| **Status code** | `201` | How was the request processed at the HTTP level? |
| **Reason phrase** | `Created` | Human-readable status description in HTTP/1.1; programs should rely on the numeric code. |
| **Response headers** | `Content-Type`, `Location`, etc. | What type is the returned data, where is the new resource, and how should it be cached? |
| **Response body** | JSON containing `id`, `status`, etc. | What data does the client receive to continue the business flow? |

The `Location` header points to the newly created resource; `id` is the warehouse's internal code, while `externalOrderId` is the code on the sales side. The field `status: "received"` is a **business status** defined by the API, not an HTTP status code. For `201`, the server may return `Location` as a valid absolute or relative URI.

### 3.1. Status code: the outcome of the call at the HTTP layer

| Common group/code | Interpretation in integration |
| --- | --- |
| `2xx` | The request was processed successfully according to the semantics of each code. |
| `200 OK` | Success, typically returning a resource or result. |
| `201 Created` | One or more resources were created. |
| `202 Accepted` | Accepted for processing, **business completion not yet guaranteed**; requires a mechanism to check progress/webhook if available. |
| `204 No Content` | Success and **no response body**. |
| `3xx` | Redirection or related to representation/cache selection. |
| `400 Bad Request` | Request is invalid at the syntax level or input conditions per the contract. |
| `401 Unauthorized` | Missing or invalid authentication credentials according to the applied mechanism. |
| `403 Forbidden` | Request understood but authorization refused. |
| `404 Not Found` | Resource not found, or the server does not want to disclose it. |
| `409 Conflict` | Request conflicts with the current state, e.g., duplicate order code according to rules. |
| `412 Precondition Failed` | A precondition such as `If-Match` is no longer true. |
| `422 Unprocessable Content` | Syntax is understood, but content cannot be processed according to rules; distinction from `400` is defined by the contract. |
| `429 Too Many Requests` | Rate limit exceeded; may include `Retry-After`. |
| `500 Internal Server Error` | The server encountered an unexpected error. |
| `502 Bad Gateway` / `503 Service Unavailable` / `504 Gateway Timeout` | An intermediary had an issue with the upstream, the service is temporarily unavailable, or the gateway timed out. |

**Do not equate `2xx` with final business success.** For example, `202 Accepted` only reports that the task has been accepted. Conversely, an HTTP error response is still a **valid protocol response**; it differs from a connection loss where the client receives no response at all.

### 3.2. Response headers and body

Commonly useful response headers:

| Header | Purpose |
| --- | --- |
| `Content-Type` | Helps the client decode the body; JSON is usually `application/json`, errors following Problem Details may be `application/problem+json`. |
| `Location` | The created URI or redirect URI depending on the status code. |
| `ETag` | Representation version identifier, supporting conditional updates and conditional caching. |
| `Cache-Control` | Declares caching policy, e.g., `no-store` for data that should not be stored in caches. |
| `Retry-After` | Suggests how long to wait before calling again in certain responses such as `429` or `503`. |
| `X-Request-Id` | Helps correlate the request with server logs when troubleshooting, if both sides use the same convention. |

The response body can be a single resource, a list of resources, an operation result, or an error representation. **A body may not exist:** a `204` response must not include content, and a `HEAD` response carries no body. The client should handle the status code and `Content-Type` before attempting to parse the body as JSON, avoiding failures when a response is valid yet empty or in a different format.

### 3.3. Error bodies should have a stable structure

Returning only `500` is not enough for the client to know whether to fix the data or retry. One structured way to describe errors is **Problem Details for HTTP APIs (RFC 9457)**:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7f2a

{
  "type": "https://api.warehouse.example/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "detail": "externalOrderId already belongs to another order",
  "instance": "/v1/orders",
  "requestId": "req-7f2a"
}
```

Here, `type` identifies the error category, `title` provides a short summary, `status` repeats the HTTP status to aid handling, `detail` explains the specific situation, `instance` references the occurrence, and `requestId` is an extension field by agreement. **Problem Details is a design choice, not the default format used by every API**. Whichever structure is chosen, keep the error schema consistent and do not expose stack traces, tokens, or sensitive personal data in responses.

## 4. Where does a request go before a response arrives?

In practice, the application server is rarely the first network point the client encounters. A possible path:

```text
Sales client
   |
   | 1. Prepare URI, method, headers, body
   v
Network / secure connection (DNS if needed, TCP + TLS or QUIC + TLS)
   |
   v
Gateway / proxy / load balancer (if any)
   |
   | 2. Routing, rate limiting, access policies
   v
Warehouse API application
   | 3. Read and decode request
   | 4. Authenticate, authorize, validate data
   | 5. Execute business logic and access database
   | 6. Build HTTP status, headers, body
   v
Gateway / network --------------> Client receives and parses response
```

With HTTP/1.1 and HTTP/2, HTTP typically runs over TCP; HTTPS uses TLS. HTTP/3 uses QUIC and is also protected by TLS. DNS lookup or connection handshakes may be skipped on a given call due to caching or connection reuse. HTTP/2 and HTTP/3 can transmit multiple concurrent requests over the same connection; the diagram above illustrates the **logical flow of a single call**.

At each hop, failures manifest differently:

| Failure point | What the client may observe | What can be concluded |
| --- | --- | --- |
| Cannot resolve domain name, cannot connect, or TLS error before sending request | DNS, connection, or certificate error; no HTTP response | No evidence that the request reached the application. |
| Gateway rejects due to authentication, quota, or rate limit | Receives `401`, `403`, or `429` with headers/body if provided by the gateway | An HTTP response was received; the backend application may not have run. |
| Application receives malformed JSON or rule violation | Typically receives `400`/`422` with error details | The request reached a component capable of input validation. |
| Gateway cannot obtain a valid response from upstream | May receive `502` or `504` | Cannot automatically infer whether upstream processed the business logic or not. |
| Client times out after sending the request | Timeout exception, possibly with no HTTP status | **Server processing state is unknown**; the response may have been lost. |

The hardest case is **the response being lost after the server has already created the order**:

1. The client sends `POST /v1/orders` with an order code and `Idempotency-Key`.
2. The warehouse successfully saves the order and sends `201 Created`, but the connection breaks before the client receives it.
3. The client reports a timeout. If it blindly resends `POST`, an API without deduplication may create a second order.
4. If the API **supports idempotency keys**, the client resends **the same key and the same payload**, and the server handles it according to its published deduplication policy (for example, returning the result of the first call). The client can also look up the order by `externalOrderId` if the API provides such a reconciliation mechanism.

Therefore, **a timeout is a client-side observation, not proof that the server canceled the operation**. Whether a retry is safe depends on the method, the nature of the operation, idempotency keys, and the contract with the server. Connection timeout, response read timeout, and overall deadline should all be defined to prevent requests from hanging indefinitely.

## 5. Coordinating components to design a reliable API

A well-designed API establishes a clear relationship between the **request**, the **HTTP outcome**, and the **business state**.

| Design need | Related components | How to apply |
| --- | --- | --- |
| Identify resources and actions | Method, path, query | Use `GET /v1/orders/{id}` to read an order; `POST /v1/orders` to create an order; document parameter semantics. |
| Avoid data misunderstandings | `Content-Type`, `Accept`, body schema | Specify JSON fields, types, required fields, units, date-time representations, and validation error codes. |
| Protect access | HTTPS, `Authorization`, permission checks | Authenticate and authorize on the server; only return data within the permitted scope. |
| Tolerate network errors | Timeout, status, `Retry-After`, `Idempotency-Key` | Retry with limits and appropriate backoff; protect operations with side effects before allowing retries. |
| Prevent overwrites during concurrent edits | `ETag` and request header `If-Match` | Update only when the held version matches; handle `412` by reloading and resolving the conflict. |
| Diagnose errors | HTTP code, error body, request ID | Return appropriate codes, consistent error structure, correlate logs with request IDs; do not expose secrets. |
| Maintain performance | Pagination queries, cache headers, compression | Limit page sizes, avoid oversized bodies, choose caching based on data characteristics. |
| Maintain compatibility | URI `/v1`, request/response schema, OpenAPI | Describe the contract clearly; assess impact before renaming/removing fields, changing types, or altering status meanings. |

Example of concurrency control: the client reads an order and receives `ETag: "v3"`; when updating, it sends `If-Match: "v3"`. If the resource has already moved to `"v4"`, the server can return `412 Precondition Failed` so the client does not silently overwrite newer data. Distinguish the **API version** in `/v1` from the **resource version** expressed via ETag: the two concepts solve two different problems.

When evolving an API, adding a response field can be compatible with clients that ignore unknown fields, but you should not assume all clients behave that way. Changes such as renaming fields, changing the type of `quantity`, making an optional field required, or changing the meaning of a status can break integrators. The contract should specify client expectations when encountering unknown fields as well as the versioning and release process.

## 6. Practice reading messages

Consider the request:

```http
GET /v1/orders/ord_8472?include=items HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Accept: application/json
```

And the response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v3"

{
  "id": "ord_8472",
  "status": "picking",
  "items": [
    { "sku": "SKU-101", "quantity": 2 },
    { "sku": "SKU-205", "quantity": 1 }
  ]
}
```

Try answering these yourself before reading the explanations:

1. **What are the method, path, and query?** — Method is `GET`; path is `/v1/orders/ord_8472`; query is `include=items`. `ord_8472` identifies the specific order.
2. **Does the request send JSON?** — No. `Accept: application/json` tells the server the client wants to **receive** JSON; the request has no body in this example.
3. **Do `200` and `"picking"` mean the same thing?** — No. `200` is the HTTP status of a successful read; `"picking"` is the order processing status defined by the warehouse.
4. **What is used to update without overwriting a newer version?** — If supported by the server, send `If-Match: "v3"` in the update request and handle the `412` case.
5. **If the client calls `POST` to create an order and times out, can it conclude the order was not created?** — No. It must check the status or retry according to the idempotency mechanism committed to by the API.

## Key Takeaways

**Request = method + resource target + headers + body (if any). Response = status code + headers + body (if any).** Together they form the communication contract, but the network can break at any point. When designing integrations, clearly specify the sent/received data, the meaning of each status, how a call is identified, and the behavior when no response is received. Those exact details determine whether systems can coordinate safely and reliably.
