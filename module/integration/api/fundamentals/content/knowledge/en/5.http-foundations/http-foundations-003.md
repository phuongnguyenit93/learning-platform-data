# Distinguishing Method, Request Target, Headers, and Message Body

In the **INTEGRATION_API_FUNDAMENTALS** module, HTTP is one of the foundations through which systems execute an **API contract**. To design and read an API call accurately, it is necessary to distinguish four parts with different responsibilities: the **method** states what operation the client wants to perform; the **request target** states which resource/destination the request is directed to; **headers** carry control information and metadata; and the **message body** carries the data payload, if any.

This lesson belongs to the chapter **HTTP Foundations and Message Structure**. We use an integration example: a sales application sends an **inventory reservation** request to a warehouse service. Distinguishing these four parts explains why the same URL can support both reading and creating resources, why `Content-Type` is not equivalent to `Accept`, and why an error in the path differs from an error in the JSON body.

## 1. What Does an HTTP Request Consist Of?

Here is an illustrative request in **HTTP/1.1 notation**:

```http
POST /v1/reservations?channel=web HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-2026-1042
X-Request-Id: req-37ac

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Breakdown:

| Part | Value from Example | Role |
| --- | --- | --- |
| **Method** | `POST` | Requests performing a creation/reservation intake operation per the contract |
| **Request target** | `/v1/reservations?channel=web` | Target resource/handler, including query parameters |
| **HTTP version** | `HTTP/1.1` | Identifies the request line format in the example |
| **Headers** | `Host`, `Authorization`, `Content-Type`, ... | Target info, authentication, representation, and processing rules |
| **Blank line** | After `X-Request-Id` | Separates the headers section and body in HTTP/1.1 syntax |
| **Message body** | JSON block | Business data sent for the server to process |

The example does not show control bytes or framing headers that an HTTP library might automatically add. In actual HTTP/1.1, lines in the header section are terminated with CRLF (`\r\n`). Choosing the right **method**, **request target**, **headers**, and **body** is the job of the API contract; connection-level packaging details are normally handled by the HTTP client/server.

```mermaid
flowchart TB
    R["HTTP Request"]
    M["Method<br/>POST"]
    T["Request target<br/>/v1/reservations?channel=web"]
    H["Headers<br/>Authorization, Content-Type, Accept..."]
    B["Message body<br/>JSON containing order ID and item list"]
    R --> M
    R --> T
    R --> H
    R --> B
```

These are **logical components**, not four separate network calls. One request is one complete message, and the client must not arbitrarily move data between parts unless permitted by the contract.

## 2. Method: What Action Is the Client Requesting?

An HTTP method is a **token describing the operation's semantics**; it is not a server function name and is not part of the URL. The method is sent together with the request target so the server or intermediary can determine how to process it.

### 2.1. Common Methods Used in APIs

| Method | Common Intent | Safe? | Idempotent? | Notes |
| --- | --- | --- | --- | --- |
| `GET` | Retrieve a resource representation | Yes | Yes | Should not be used for operations intended to change business state |
| `HEAD` | Receive metadata equivalent to `GET`, without a response body | Yes | Yes | Useful for checking metadata or existence per API policy |
| `POST` | Submit data for processing, often creating a resource or initiating a task | No | Not by default | Can produce duplicate side effects when sent repeatedly |
| `PUT` | Create or replace the state of the resource at the target URI per the contract | No | Yes | Repeating the same request has the same intended effect as a single call |
| `PATCH` | Request a partial modification of a resource's state | No | Not by default | Can be designed to be idempotent if the update semantics allow |
| `DELETE` | Request deletion/removal of a link as defined by the API | No | Yes | A second deletion may return a different status than the first |
| `OPTIONS` | Query permitted/supported communication options | Yes | Yes | Also appears in browser CORS preflight requests |

The **safe** and **idempotent** properties belong to the HTTP method semantics per the specification, rather than describing whether server code writes logs or metrics:

- **Safe:** the client does not request a change in business state. A `GET` may cause the server to write an access log, but it should not silently create an order.
- **Idempotent:** sending the same request multiple times has the same **intended effect on the server** as sending it once. Responses do not have to be identical; for example, the first `DELETE` may return `204`, and the next `404`.
- **Not idempotent by default:** `POST` can be designed to be safe on retry via `Idempotency-Key` or a unique business ID, but **the `POST` method itself does not provide that guarantee**.

Methods are case-sensitive at the protocol level; use standard uppercase names like `GET` and `POST`. Do not change `post` into arbitrary variants and assume every server treats it like `POST`.

### 2.2. Same Request Target, Different Method

Consider the same path `/v1/reservations`:

```http
GET /v1/reservations HTTP/1.1
Host: api.warehouse.example
Accept: application/json
```

Intent: **read the list** of reservations, if the API supports it.

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}
```

Intent: **create a new reservation request**, if specified by the contract. Having the same path does not mean the two requests do the same thing. With `PUT /v1/reservations/res_8472`, the target is an already identified resource and its replace/create semantics depend on the contract.

**Do not use a success status code to guess the method.** `200` can come from either `GET` or `POST`, whereas `201 Created` usually corresponds to resource creation. The method specifies the requested action; the status reports the outcome of the call.

### 2.3. Method Does Not Determine All Business Logic

HTTP only provides general semantics. For example, `POST /v1/reservations` requires documentation specifying concrete business rules: can it reserve partially or must all SKUs be available? Is there a reservation expiration time? Must the order ID be unique? What is returned if inventory is out of stock? Are retries supported?

Thus, an API that follows HTTP for methods can still be incompatible in **contract semantics** if two systems interpret business rules differently.

## 3. Request Target: Where Is the Request Aimed?

In an HTTP/1.1 request line, the **request target** is the part between the method and the version, for example:

```text
POST /v1/reservations?channel=web HTTP/1.1
^^^^ ^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^
method        request target       version
```

The request target is not identical to the full URL. The full URL may be:

```text
https://api.warehouse.example/v1/reservations?channel=web
  |                 |                   |          |
scheme             host                path       query
```

In the common case where a client sends directly to an origin server over HTTP/1.1, the request line uses **origin-form** (`/path?query`), while the host sits in the `Host` header. This difference explains why the request line in the example does not include `https://api.warehouse.example`.

### 3.1. Path and Query Have Different Roles

| Component | Example | Contract Meaning |
| --- | --- | --- |
| **Path** | `/v1/reservations/res_8472` | Selects a specific reservation resource |
| **Path parameter** | `res_8472` | Resource identifier placed inside the path |
| **Query string** | `?status=reserved&limit=20` | Selects query options: filtering, limits, pagination, etc., if defined by the API |
| **Fragment** | `#details` at the end of a URL | Interpreted by the client; **not sent in the HTTP request target** |

`/v1/reservations?status=reserved` can be used to fetch a filtered list; `/v1/reservations/res_8472` targets a specific record. However, there is no absolute rule that "queries never participate in identification": the URI includes the query, and the API has the right to define its meaning.

When constructing a URI, **character encoding** matters. A SKU containing `/` cannot be concatenated directly as an arbitrary path segment; that delimiter can change routing. Use a URI builder and percent-encoding per API rules, and align decoding across server/gateway. Paths are often case-sensitive; do not automatically turn `SKU-A` into `sku-a`.

**Do not put credentials or secrets in the query.** URLs commonly appear in logs, history, monitoring tools, and intermediaries.

### 3.2. Four Request Target Forms in HTTP/1.1

Besides the commonly used origin-form, HTTP/1.1 has forms for special scenarios:

| Form | Request Line Example | When Encountered |
| --- | --- | --- |
| **origin-form** | `GET /v1/items/123?include=stock HTTP/1.1` | Most direct calls to an origin server |
| **absolute-form** | `GET http://api.example.test/v1/items HTTP/1.1` | Certain requests sent to an HTTP proxy per protocol rules |
| **authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Establishing a tunnel through a proxy using `CONNECT` |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | `OPTIONS` querying the capabilities of the server as a whole |

**Do not choose absolute-form or authority-form simply because they look "more complete".** Those forms have specific protocol semantics related to proxies and tunnels. Applications calling regular JSON APIs to read/write resources use origin-form when speaking HTTP/1.1 directly to an origin. Proxies, gateways, and HTTP clients normally handle the appropriate representation themselves.

**HTTP/2 and HTTP/3 do not transmit text request lines like HTTP/1.1.** Instead, the corresponding values are conveyed via pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` per the protocol. Although the wire representation differs, the concepts of **method** and **request target** remain intact.

### 3.3. The Target Does Not Authenticate the Caller

A path containing `/v1/warehouses/WH-HCM` does not mean the caller is allowed to view warehouse `WH-HCM`. The server must authenticate the caller and check permissions **against the actual resource**. Relying on the client knowing a URI to grant access can lead to unauthorized reading or modification of another party's data.

## 4. Headers: Control Fields and Metadata

Headers are `name: value` fields in HTTP/1.1 (with corresponding encoded forms in HTTP/2 and HTTP/3). They express **auxiliary information for message processing**: destination, content type, authentication mechanism, cache conditions, tracing, and many other attributes.

### 4.1. Common Headers in APIs

| Header | From Which Side? | Practical Role |
| --- | --- | --- |
| `Host: api.warehouse.example` | HTTP/1.1 Request | Identifies the target host/authority the client is addressing |
| `Authorization: Bearer ...` | Request | Carries authentication credentials per the published API mechanism |
| `Content-Type: application/json` | Request or response with content | Indicates the media type of the accompanying content/representation |
| `Accept: application/json` | Request | Client declares media types acceptable in the response |
| `Accept-Language: vi` | Request | Hints preferred response language if the API supports language negotiation |
| `Idempotency-Key: ...` | Request per contract | Supports deduplication when implemented by the provider |
| `If-Match: "v3"` | Request | Allows operation only if the ETag validator matches the precondition |
| `X-Request-Id: ...` / `traceparent` | Request/response per convention | Correlates logs or distributed tracing |
| `Cache-Control: no-store` | Can appear in either direction | Controls caching per the field's specific semantics |
| `Location: /v1/reservations/res_8472` | Appropriate response | References the created resource or redirect destination |
| `Retry-After: 5` | Response in appropriate cases | Hints that the client should delay retrying, e.g., with `429` or `503` |

Header names are case-insensitive: `Content-Type` and `content-type` refer to the same field name. **Values** have rules specific to each header and should not be arbitrarily re-cased, split/merged, or interpreted freely. Some headers may repeat or carry multiple values per the spec; do not assume every repeated header can be comma-joined without altering meaning.

### 4.2. Content-Type Differs from Accept

This is a very common source of confusion:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Accept: application/problem+json, application/json

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}
```

- `Content-Type` says: **"I am sending JSON content."**
- `Accept` says: **"I can receive these media types from the server."**

If a client sends XML when the API only supports JSON, the server may return `415 Unsupported Media Type`. If a client only requests a response format the server cannot supply under content negotiation, `406 Not Acceptable` may be appropriate. Not every server implements negotiation the same way; the contract must document concrete behavior.

A response might be plain JSON on success and **Problem Details** (`application/problem+json`) on error, if the API adopts that error standard. Clients should inspect **both the actual response status and Content-Type**, rather than assuming the body for every status shares the success schema.

### 4.3. Headers Cannot Arbitrarily Replace the Body

Headers are suitable for **small control metadata structured per HTTP rules**. A long list of SKUs and quantities belongs in the JSON body, not stuffed into a custom header. Proxies, gateways, and HTTP servers often limit header sizes; oversized headers can be rejected.

Conversely, some information belongs in headers rather than mixed into JSON: `Authorization` carries HTTP credentials per the chosen mechanism; `If-Match` carries update preconditions; `Content-Type` describes the representation. **Do not move tokens into the query or body just so "everything is JSON"** if the chosen authentication protocol requires a header.

### 4.4. Headers and Trust Boundaries

- Tokens in `Authorization` are sensitive data. Do not log them verbatim into access logs, traces, or error messages.
- Headers like `Forwarded` and `X-Forwarded-For` can carry proxy metadata, yet **can be spoofed if accepted directly from clients**. Only trust values set by trusted proxies.
- Do not build absolute URLs or grant permissions based on unvalidated `Host` or `X-Forwarded-Host` values.
- Headers containing untrusted input must be validated by the HTTP stack and application to prevent response splitting, header injection, or HTTP parsing discrepancies across proxies.

## 5. Message Body: The Exchanged Payload (If Any)

The **message body** is a sequence of bytes structured according to the protocol's message framing. In APIs, the body typically carries a **representation** such as JSON, text, form data, multipart, or binary data. JSON in the reservation example is just one encoding choice; HTTP does not default bodies to JSON.

### 5.1. A Body Can Be Present, Empty, or Absent

| Case | Example | Interpretation |
| --- | --- | --- |
| Request with JSON body | `POST` with `{"quantity":2}` | Actual data sent for processing |
| Request without a body | `GET /v1/inventory/SKU-101` | Client specifies resource and other control fields |
| Body of 0 bytes | Valid message with an empty body | Zero content bytes; depending on the API, valid or invalid |
| Body containing JSON `null` | Byte sequence `null` | **Has a body** whose JSON value is null; not equivalent to an empty body |
| Body containing JSON `{}` | Byte sequence `{}` | Has an empty JSON object; schema may allow or reject it |

The three cases—**"no body sent"**, **0-byte body**, and **JSON `null`/`{}`**—can lead to different processing outcomes. The API contract must specify required fields, nullability, empty arrays, defaults, and data types rather than leaving clients to guess.

Not every method needs a body: `GET` normally has no request body; content in a `GET` body has no universally accepted HTTP semantics and some intermediaries may reject it. `POST`/`PUT` typically carry representations, though there is no rule making them "always mandatory" for every endpoint. For `DELETE`, do not rely on a body carrying semantics not supported by both sides and intermediaries.

### 5.2. Body Schema Determines Business Correctness

Example reservation body:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {
      "sku": "SKU-101",
      "quantity": 2
    }
  ]
}
```

The contract needs to explain:

- Is `externalOrderId` the sales system's ID, and is it unique per tenant/store or globally?
- Must `warehouseId` be a warehouse the caller is authorized to use?
- Can `items` be empty, and what is the maximum number of line items?
- Is `quantity` a positive integer or decimal, and what is the unit?
- If the body includes unknown fields, does the provider ignore them or return an error?
- Is a reservation request processed **all-or-nothing** or allowed to succeed partially?

HTTP can faithfully deliver exact JSON bytes while **the meaning of the data is still wrong** if provider and consumer disagree on units or rules. That is why documenting the schema is only one part of an API contract.

### 5.3. Bytes, Encoding, and Framing

A body consists of bytes; decoding it properly requires knowing its media type and related rules. For instance:

```http
Content-Type: application/json
Content-Encoding: gzip
```

In this example, the JSON content has been gzip-compressed at the representation layer, and the receiver must decompress it properly before parsing JSON. `Content-Encoding` differs from `Content-Type`: one indicates additional encoding applied to the representation, while the other indicates the media type.

In HTTP/1.1, framing can use `Content-Length` or `Transfer-Encoding: chunked` per HTTP rules. **Do not send conflicting combinations** of framing headers; differing interpretations across intermediate layers can cause serious bugs. In HTTP/2 and HTTP/3, messages are carried over protocol frames, **without HTTP/1.1's `Transfer-Encoding: chunked`**.

HTTP libraries usually set framing and encoding automatically. API developers should focus on schema, payload volume, size limits, compression, and body validation; avoid manually miscalculating `Content-Length` when bodies contain Unicode characters or compression.

### 5.4. Request Body and Response Body Are Two Different Directions

A response to a successful call might be:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472
Cache-Control: no-store

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "status": "reserved"
}
```

In the **request**, the body describes data provided by the client. In the **response**, the body describes the outcome/representation returned by the server; the two bodies **do not have to share the same schema**. The start of an HTTP/1.1 response has a **status line** (`HTTP/1.1 201 Created`) instead of a method and request target. A response also has headers and may have a body.

For example, `204 No Content` indicates success **without a response body**. Responses to `HEAD` also carry no body; a client that blindly tries to parse every response as JSON will fail even when the protocol is strictly followed.

## 6. How the Parts Work Together to Form an API Contract

Let us trace the logical path of a reservation request:

```mermaid
sequenceDiagram
    autonumber
    participant C as Sales Client
    participant G as Gateway
    participant W as Warehouse API
    participant D as Database
    C->>G: POST /v1/reservations?channel=web
    Note over C,G: Headers: Authorization, Content-Type, Idempotency-Key
    Note over C,G: Body: order ID, warehouse, SKU, quantity
    G->>W: Forward request by method + target + policy
    W->>W: Check permissions and body schema
    W->>D: Save reservation request
    D-->>W: Result
    W-->>G: 201 Created + Location + JSON
    G-->>C: Response
```

From the consumer's perspective, each part serves a distinct verification purpose:

| If You Change... | Potential Consequence | How to Analyze |
| --- | --- | --- |
| `POST` to `GET` | Intent changes from create/process to read; route may not support it | Check method against contract and `405 Method Not Allowed` when appropriate |
| `/v1/reservations` to `/v1/reservation` | Request hits a different route; may return `404` | Check request target and routing |
| `?channel=web` to `?channel=partner` | Business metadata/source classification may change | Review how the contract defines query parameters and related permissions |
| Omit `Authorization` | Caller has not supplied credentials per the mechanism used | May receive `401 Unauthorized` |
| Send `Content-Type: text/plain` with JSON body | Server may reject the declared media type | May receive `415 Unsupported Media Type` |
| Omit `warehouseId` in body | Insufficient data to validate/select the warehouse | Validation error per contract, e.g., `422` |
| Use `quantity: -2` | Body may be syntactically valid JSON yet violate business rules | Validation/business error; no reservation created |
| Retry `POST` after a timeout | May create a duplicate record if the provider lacks deduplication | Use agreed idempotency or look up the result |

**You cannot look at just one field to assert overall behavior.** For example, `Content-Type: application/json` does not prove the body is valid; `Authorization` does not prove the caller has permission on the target warehouse; the `POST` method does not prove the server succeeded in creating the resource.

## 7. Mistakes to Avoid When Designing Integrations

### Mistake 1 — "The method is the endpoint name"

False. The method represents the HTTP action, whereas the endpoint describes the access point/route and its corresponding contract. `GET /v1/reservations` differs from `POST /v1/reservations` even on the same path.

### Mistake 2 — "The request target is the entire URL"

Not always true. In HTTP/1.1 origin-form, the target usually has only the path and query; the authority lives in `Host`. HTTP/2 and HTTP/3 pass these values through pseudo-headers. You must understand the specific format when reading logs or proxy traces.

### Mistake 3 — "Everything after ? is a header"

False. `?status=reserved` is the **URI query**, not a header. Headers appear as separate fields. They differ in placement, encoding, and impact on caching/logging.

### Mistake 4 — "Content-Type: application/json means the server must return JSON"

False. A request's `Content-Type` states the media type of the **body being sent**. `Accept` is the mechanism for the client to declare the media type it **wishes to receive**. The actual response still depends on the server and status code.

### Mistake 5 — "A request without a body is invalid"

False. Many valid `GET`, `HEAD`, and `DELETE` calls have no body. Conversely, `POST` with an empty body may be valid or invalid depending on the endpoint contract.

### Mistake 6 — "Syntactically valid JSON means contract-compliant"

False. Syntactically valid JSON can still miss fields, have wrong types, exceed limits, or violate permissions and business rules. Validators/schemas and the server must enforce those constraints.

### Mistake 7 — "A timeout means the POST definitely did not execute"

False. A client can time out **after the server has committed successfully and the response was lost**. Do not blindly retry operations with side effects; use an agreed idempotency or reconciliation strategy.

## 8. Practice with an HTTP Message

Given the request:

```http
PATCH /v1/reservations/res_8472?notify=false HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "res-v3"

{"note":"Customer requested afternoon delivery"}
```

Assume the contract supports `PATCH` with JSON Merge Patch (RFC 7396) and the `note` field. Identify:

1. **What is the method?** — `PATCH`; requests a partial update of the resource according to the API's rules.
2. **What is the request target?** — `/v1/reservations/res_8472?notify=false`; the path identifies the reservation record, and the query carries the `notify` parameter per contract.
3. **Which header describes the body being sent?** — `Content-Type: application/merge-patch+json`.
4. **Which header describes the desired response type?** — `Accept: application/json`.
5. **Where is the body, and what does it contain?** — The JSON block after the blank line, updating the `note` field.
6. **Which header helps prevent overwriting recent changes by others?** — `If-Match: "res-v3"`; if the ETag no longer matches, the server can return `412 Precondition Failed`.
7. **If the client moves `notify=false` into the body without updating the contract, is the result equivalent?** — No guarantee; the server reads the parameter from the query, while the body schema might reject unknown fields or interpret the content differently.

### Example Using an HTTP Tool

During practical testing, `curl` can be used to systematically observe method, request target, headers, and body. The following command is **for syntax illustration only**; the `.example` domain is not a live API to call:

```bash
curl --include --request POST \
  'https://api.warehouse.example/v1/reservations?channel=web' \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --header 'Idempotency-Key: checkout-demo-1' \
  --data '{"externalOrderId":"order-demo-1","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}'
```

The command omits `Authorization`, so if a real API requires authentication, it may return an authentication error. When testing with real credentials, do not put tokens into terminal history, shared logs, or study reports. For requests with side effects, run only against permitted test environments and test data.

## 9. Checklist When Reading or Writing a New Endpoint

Before publishing an API contract, verify each part:

| Part | Questions That Must Be Answered |
| --- | --- |
| **Method** | Is the action read, create, replace, partial update, or delete? Is it safe/idempotent? |
| **Request target** | What do path/ID/query define? How are characters encoded? Are versioning and pagination covered? |
| **Headers** | What authentication is needed, how are caching/idempotency/versions controlled, and which `Content-Type` and `Accept` values are supported? |
| **Message body** | Is it required? What are the schema, limits, null/empty rules, numeric types, units, unknown fields, and validation rules? |
| **Corresponding response** | What are the status, headers, and success/error bodies; do `204` or `HEAD` have a body? |
| **Network errors and retries** | On timeout or lost response, how does the consumer look up status or safely retry? |
| **Security, performance, compatibility** | How are resource permissions, header/body size limits, pagination, and backwards compatibility for older clients handled? |

## Key Takeaways

**Method = what you want to do. Request target = where you are aiming. Headers = control information and metadata. Message body = payload data transmitted (if any).** In HTTP/1.1, the method and request target are in the request line, headers precede the blank line, and the body follows it; HTTP/2 and HTTP/3 use different wire representations while preserving the same logical meaning.

When designing APIs between systems, all four parts must follow one unified contract: semantically correct method, accurately identified target resource, clear processing conditions in headers, and business-valid body schema. This enables consumers and providers to distinguish HTTP errors, data errors, permission errors, and network failures, and to design retry, compatibility, and security mechanisms suited to integration needs.
