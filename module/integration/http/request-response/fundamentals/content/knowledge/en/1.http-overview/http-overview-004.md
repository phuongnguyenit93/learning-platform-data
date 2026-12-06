# The Requester (Client), the Responder (Server), and HTTP Messages

## 1. The Big Picture: Who Asks, Who Answers, and What Do They Agree On?

When a person opens a product page, the browser needs to fetch data from the retail system. When that person clicks "Buy", the app needs to send order details and receive the outcome. If each side invented its own custom communication format, integration would be hard to test, hard to replace, and hard to diagnose when errors occur.

**HTTP (Hypertext Transfer Protocol)** provides an application-layer exchange convention: the **client** proactively sends a **request** to the **server**, and then the server sends back a **response** tied to that request. HTTP defines the semantics of methods, request targets, statuses, metadata fields, and message contents. With HTTPS, exchanged data is also protected by TLS/QUIC.

Two core roles:

| Role | Responsibility in an HTTP call | Examples |
|---|---|---|
| **Client (requester)** | Chooses target, method, headers, and body if needed; sends request; receives and interprets response; handles timeouts or connection errors. | Browser, mobile app, Java HTTP client, a backend calling another API. |
| **Server (responder)** | Listens for and receives requests; validates, routes, executes the appropriate action; returns status, headers, and body if present. | Web server, REST API, gateway receiving external requests, microservice handling internal calls. |

Key reminder: **client and server are roles of a single interaction**, not "personal device" vs. "mainframe computer". A service is simultaneously a server to the mobile app and a client when it calls the inventory service itself. HTTP also does not require the client and server to be written in the same programming language.

> A request is essentially "What do I want from which resource, under what conditions?". A response is "How did the server handle that request and what is it returning?". Both messages must be read together with HTTP semantics, not just by looking at the JSON body.

## 2. Roles Can Flip Within the Same Business Flow

Suppose the retail app queries the order API, and the order API in turn queries the inventory API:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant G as API Gateway
    participant O as Order service
    participant I as Inventory service
    B->>G: POST /orders
    G->>O: Forward request
    O->>I: GET /inventory/P-42
    I-->>O: 200 OK + inventory
    O-->>G: 201 Created + order
    G-->>B: 201 Created + order
```

In this chain:

1. **The browser is the client** of the gateway.
2. **The gateway is the server** to the browser, yet can also act as a **client** when forwarding the request to the order service.
3. **The order service is the server** for the call from the gateway, and simultaneously the **client** of the inventory API.
4. **The inventory service is the server** for the inventory-read request.

Each arrow has its own request/response. HTTP statuses belong to **the corresponding call**: the inventory API returning `200` does not guarantee the order API will return `201`; creating the order still requires validation and writing data. A single user request can trigger multiple sub-requests, introducing multiple sources of latency and failure.

Systems can also be arranged differently: a browser calling an API directly, a load balancer distributing across instances, or a CDN serving cached content. How they are organized does not change the principle that the client initiates a request and the receiver produces a response.

## 3. What Components Make Up an HTTP Message?

An HTTP message pair can be understood via this diagram:

```mermaid
flowchart LR
    C[Client] -->|Request: method + target + headers + optional body| S[Server]
    S -->|Response: status + headers + optional body| C
```

| Component | In a request | In a response |
|---|---|---|
| **Control information** | Method and request target; e.g., `GET /v1/products/P-42`. | Status code; e.g., `200 OK`. |
| **Header fields** | Metadata about target, send/receive formats, permissions, cache conditions, content. | Metadata about returned data type, resource location, caching policy, retry hints... |
| **Body** | Outgoing data if the operation requires it, e.g., order-creation JSON. | Resource representation or error details if the response has a body. |

In the human-readable text format of **HTTP/1.1**, a request begins with a *request line*, and a response begins with a *status line*. Following that are the headers, a blank line marking the end of the headers, and then the body (if any). The line ending in HTTP/1.1 is **CRLF** (`\r\n`), and the order of lines in examples represents the logical order on the wire.

```text
REQUEST                         RESPONSE
METHOD target HTTP/1.1           HTTP/1.1 status reason
Header-Name: value              Header-Name: value
Header-Name: value              Header-Name: value
                                  
[optional request body]         [optional response body]
```

**Do not confuse this illustrative representation with the wire bytes of every version.** HTTP/2 and HTTP/3 represent control fields using pseudo-headers and use binary frames, yet still preserve method, status, header, and content semantics. Lines such as `Host` or `HTTP/1.1 200 OK` are shown here primarily so learners can observe them easily.

### A Message Does Not Always Have a Body

- `GET` typically carries no request body; `GET` request content has no universally defined semantics, so many systems do not support a body on `GET`.
- `POST`, `PUT`, and `PATCH` commonly have a body, though presence and schema depend on the API contract.
- `HEAD` responses have no body; `204 No Content` and `304 Not Modified` also carry no response content under HTTP semantics.
- A `200 OK` response to a `GET` request usually has a body, but the client must still obey the status and actual framing received.

## 4. Reading a Complete GET Request

Suppose the client wants to read inventory for product `P-42`. Full URL:

```text
https://api.shop.example/v1/products/P-42?view=inventory
```

URL breakdown:

| Component | Example | Meaning |
|---|---|---|
| Scheme | `https` | Accesses the resource over protected HTTP. |
| Host | `api.shop.example` | Hostname of the service or gateway. |
| Port | Implicit `443` | Default port for HTTPS if not specified. |
| Path | `/v1/products/P-42` | Product resource per API design. |
| Query | `view=inventory` | Additional parameter for the representation to read. |

If the URL has a fragment `#stock`, the fragment **is not sent in the HTTP request**; that part is handled by the client. Queries can appear in logs and access history, so never use queries to pass secret tokens.

Illustrative request:

```http
GET /v1/products/P-42?view=inventory HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Authorization: Bearer <access-token>

```

Meaning of each part:

1. `GET` is the method: read a representation of the resource without requesting a business state change.
2. `/v1/products/P-42?view=inventory` is the *origin-form* request target commonly seen when a client sends directly to an origin server.
3. `HTTP/1.1` is the version represented in the request line.
4. `Host` identifies the target hostname in HTTP/1.1.
5. `Accept` says the client wants to **receive** JSON content; `Accept-Language` expresses preferred language.
6. `Authorization` carries credentials per the hypothetical API's security mechanism. It does not by itself prove the client is granted every permission; the server must still authenticate and authorize.
7. The blank line ends the headers; this request **has no body**.

For `GET`, HTTP defines the method as **safe** and **idempotent**. Safe means the client does not intend to request a business side effect, even though the server may still log or count views. Idempotent means repeating the same intent has an intended effect equivalent to sending it once; returned data can still change due to the outside world.

### URL and Request Target Do Not Always Match

The URL `https://api.shop.example/...` is used by the client to pick the connection and destination. However, the example request line only includes **path + query**, while the host sits in the `Host` header. When sending through a forward proxy or using the `CONNECT` method, the request target form can differ. HTTP/2 and HTTP/3 use pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` to express the corresponding information.

## 5. Reading the Response for GET: Status, Headers, and JSON

Suppose the server succeeds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v5"
Content-Length: 45

{"id":"P-42","name":"Notebook","available":5}
```

The illustrative JSON body contains only ASCII characters, totaling **45 UTF-8 bytes**, so `Content-Length: 45` matches this payload. If the body contains multi-byte Unicode characters such as accented Vietnamese, do not confuse **character** count with **byte** count. In the actual protocol, content framing also depends on version and transfer method; not every response is required to include `Content-Length`.

| Field | How the reader should interpret it |
|---|---|
| `HTTP/1.1 200 OK` | The server returns an HTTP success result for the read request. |
| `Content-Type: application/json` | The returned body is JSON and needs to be parsed per the agreed schema. |
| `Cache-Control: private, max-age=30` | Private caches may reuse the response during its freshness lifetime per caching policy. |
| `ETag: "p42-v5"` | Representation version identifier supporting cache revalidation. |
| `Content-Length: 45` | Content size transferred in the HTTP/1.1 example is 45 bytes. |
| `available: 5` | Available quantity from the returned representation; not yet a stock-hold commitment. |

A client should not equate a `200` response with "everything in the business process is complete". `200` only affirms that the request was processed successfully under HTTP semantics; whether the content matches the schema or reflects the expected business state must be checked further.

A properly programmed client reads the **status first**, inspects necessary headers, and then decides how to read the body. For instance, a `204 No Content` response must not be forced through JSON parsing. A `304 Not Modified` response must be handled together with the cached copy rather than trying to read a new body.

## 6. POST: Client Sends a Body for the Server to Change State

Suppose the user wants to purchase two `P-42` items. The client creates a new request:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Idempotency-Key: create-order-demo-204
Content-Length: 27

{"sku":"P-42","quantity":2}
```

The JSON body above is **27 UTF-8 bytes** long. From the example, we distinguish:

- `POST` expresses a request for the target resource to process the payload; **creating an order** is the convention of this hypothetical API.
- `Content-Type` is the media type of the **outgoing request body**, different from `Accept`, which is the media type the client **wants to receive in the response**.
- `Authorization` carries credentials; the server must verify permission to place an order.
- `Idempotency-Key` is an additional convention **that only takes effect when the API server supports** recording and deduplicating requests.
- `Content-Length` helps determine content length in the HTTP/1.1 example; HTTP libraries usually manage this framing field automatically.

The hypothetical server creates the order successfully:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/order-204
Cache-Control: no-store
Content-Length: 37

{"id":"order-204","status":"created"}
```

The JSON response is **37 UTF-8 bytes** long. `201 Created` reports resource creation; `Location` gives the URI of the newly created order; `Cache-Control: no-store` directs caches not to store the response message. The client can keep the ID to call `GET /v1/orders/order-204` per its access permissions.

Nevertheless, a business status of `created` does not mean "delivered" or "paid". If ordering is handled in the background, the server may use `202 Accepted` with a job tracking ID: that only confirms the request was accepted for processing, not that the final outcome succeeded.

### If the Server Rejects Order Creation

For example, if inventory is insufficient, the API might use `409 Conflict` with an error body:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store
Content-Length: 54

{"code":"OUT_OF_STOCK","message":"Insufficient stock"}
```

The error body in the example is **54 UTF-8 bytes** long. The response has a status and metadata structurally similar to a success response, yet carries a different meaning. The client needs to inspect the status and error schema, then inform the user or adjust the request. The exact choice of status and error format must be agreed upon by both sides in the API contract.

## 7. Headers Are Semantic Metadata, Not Arbitrary Strings

Headers have a name and a value; **field names are case-insensitive** under HTTP semantics. Most commonly seen header names use forms like `Content-Type`, yet `content-type` is the exact same field. Header order generally has no special meaning, except for specific rules regarding field semantics and combining values.

| Header | Typical sender | Role |
|---|---|---|
| `Host` / `:authority` | Request | Identifies the target host according to the HTTP version. |
| `Authorization` | Request | Sends credentials for the API's authentication mechanism. |
| `Content-Type` | Both | Describes the media type of the body in **the message currently being sent**. |
| `Accept` | Request | Representation format the client wants to receive. |
| `Accept-Language` | Request | Client's preferred language. |
| `Content-Language` | Response (or request with content) | Language of the representation. |
| `Accept-Encoding` / `Content-Encoding` | Request / Response | Acceptable / applied content encodings (e.g., compression). |
| `Cache-Control`, `ETag`, `If-None-Match` | Response / conditional request | Caching policy and representation revalidation. |
| `Location` | Response | Redirect URI or location of newly created resource, depending on status. |
| `Retry-After` | Response | Suggested wait time before retrying in applicable cases. |
| `traceparent` / custom request ID | Often both directions | Links tracing information across services. |

### Content Negotiation in Practice

A client can send:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

The server is allowed to pick a suitable representation depending on its capabilities. If the response has multiple variants by `Accept-Language`, the server can use `Vary: Accept-Language` so caches know that requests with different headers may receive different bodies. If the response format requested by the client is unsupported, `406 Not Acceptable` may be appropriate; if the **request body media type** is unsupported, `415 Unsupported Media Type` is the typical code.

Do not infer from `Accept: application/json` that the request body is JSON. The `GET` request above has no body; meanwhile, a `POST` could send `image/png` and want to receive JSON describing the processing result.

## 8. Status Codes: Semantics of the Answer

Status codes consist of three digits; the first digit identifies the class:

| Group | Meaning | Examples |
|---|---|---|
| **1xx** | Provisional information during the exchange. | `100 Continue`, `103 Early Hints` |
| **2xx** | Request was processed successfully under HTTP semantics. | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| **3xx** | Redirection or serving cache validation mechanisms. | `301`, `302`, `303`, `304`, `307`, `308` |
| **4xx** | Issue with the request or client-side conditions. | `400`, `401`, `403`, `404`, `409`, `415`, `422`, `429` |
| **5xx** | Server or an intermediate component failed to complete processing. | `500`, `502`, `503`, `504` |

Some easily confused pairs:

- `401 Unauthorized` usually means the client lacks or has invalid credentials; `403 Forbidden` means the server understands the request but refuses permission.
- `400 Bad Request` relates to an issue in the request; `422 Unprocessable Content` may be used for syntactically valid content that cannot be processed under API rules.
- `502 Bad Gateway` is an invalid response from upstream; `504 Gateway Timeout` is a gateway waiting too long for upstream.
- `204 No Content` indicates success with no body; `304 Not Modified` states that the stored cache matches the validation condition and carries no response body.

In HTTP/1.1, the status line may include a *reason phrase* like "OK". In HTTP/2 and HTTP/3, the `:status` pseudo-header carries the status code; reason phrases are absent from the message representation. **Clients must rely on the status code**, not on the reason phrase, which can vary between servers.

## 9. How Do Client and Server Traverse the Network and Connections?

Typical flow with an HTTPS URL:

```mermaid
flowchart TD
    A[Client parses URL] --> B[Resolve domain name if needed]
    B --> C[Select or create secure connection]
    C --> D[Transmit request]
    D --> E[Server / proxy receives and processes]
    E --> F[Transmit response]
    F --> G[Client reads status, headers, body]
```

Protocol level and connection level must be kept distinct:

| Protocol | Transport characteristics | Impact on request–response |
|---|---|---|
| **HTTP/1.1** | Text messages over TCP; TLS if HTTPS is used; connections are typically reused. | Multiple requests can use the same connection over time; no need for a new handshake per request. |
| **HTTP/2** | Binary frames over TCP, header compression, and multiplexing multiple streams; public web typically uses TLS. | Multiple request–response exchanges can run concurrently on streams of the same connection. |
| **HTTP/3** | Runs over QUIC via UDP, built-in TLS 1.3, supports multiplexing multiple streams. | Reduces a stream's data being blocked by packet loss belonging to another stream as in TCP. |

Do not equate **one request = one TCP connection**. Also do not conclude that reusing the same connection turns two requests into a single business transaction. HTTP is stateless at the application layer: each request must carry sufficient context for the server to interpret it, even though the application can still store login state and orders.

TLS provides an encrypted channel and server authentication for HTTPS; the application must still verify for itself whether the user has permission to read or modify the resource. Infrastructure may terminate TLS at a gateway before forwarding internal requests, in which case subsequent hops must be protected appropriately according to system requirements.

## 10. How Do Intermediaries Affect Messages?

A client may contact one endpoint, yet the response comes from or passes through several components:

```mermaid
flowchart LR
    C[Client] --> P[CDN / Reverse proxy]
    P --> G[API Gateway]
    G --> S[Origin server]
```

These components can:

- **Reverse proxy/gateway:** route URLs, load balance, perform preliminary auth, rate limit, log, or transform certain headers.
- **CDN/cache:** return stored content when HTTP policy permits, without necessarily hitting origin for every request.
- **Forward proxy:** access targets on behalf of the client; certain request-target forms and tunnel setup differ from requests sent directly to origin.
- **Load balancer:** distribute requests to an instance capable of serving them.

Two kinds of metadata must be understood: metadata with **end-to-end** semantics (such as `Content-Type`, `ETag`) and metadata meaningful only for **a single connection/hop**. In HTTP/1.1, `Connection` specifies certain hop-by-hop fields; connection-hop fields are not forwarded as end-to-end metadata. In HTTP/2 and HTTP/3, HTTP/1.1-style connection headers such as `Connection` are forbidden in messages per those versions' own rules.

When measuring latency, do not assume all elapsed time is inside the final server. A request can be slow due to DNS, TLS, network, queueing at the gateway, connecting to upstream, or database queries. A gateway returning `504` is **the gateway's HTTP response**, even though upstream may not have returned a result in time.

## 11. Caching and Redirects: Not Every Request Reaches Origin or Returns 200

### Caches Can Serve Representations on the Server's Behalf

Suppose the product-read response includes:

```http
Cache-Control: private, max-age=30
ETag: "p42-v5"
```

A private cache may use the representation during its freshness lifetime per policy; when revalidation is needed, it sends a conditional request:

```http
GET /v1/products/P-42?view=inventory HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v5"

```

If the corresponding representation has not changed, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v5"
Cache-Control: private, max-age=30

```

`304` contains no body; the client/cache reuses the stored representation. If it changed, the server may return `200 OK` with a new body. `no-cache` means **revalidation is required before reusing** a stored response, not "do not store"; `no-store` is the directive asking not to store the response.

**Caching affects data freshness.** Inventory displayed from a `GET` may have changed before the server processes an order `POST`; order placement must re-verify business conditions.

### A Redirect Is a Response Type Asking to Process the Next Target

When an endpoint moves, the server may return:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

Codes `307` and `308` preserve method and body when the client follows the redirect; `303 See Other` directs retrieving the new resource with `GET` (or `HEAD` when applicable). With `301` and `302`, some historical clients may convert `POST` to `GET`. Never confuse `304 Not Modified` with a redirect to another URL.

When writing an HTTP client, understand **whether the library follows redirects automatically**, the hop limit, whether method/body are preserved, and whether credentials are re-sent to the new origin. Auth headers must not be forwarded to untrusted hosts.

## 12. What If the Client Receives No Response?

An HTTP call may fail to receive a final response: DNS failure, TLS handshake error, unable to open connection, network drop, or client timeout. **Transport errors without an HTTP response have no HTTP status code to read.** For example, `curl` may print `000` when no HTTP code is received, yet `000` is not an HTTP status.

A serious case arises in write requests:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: POST /v1/orders
    Note over S: Created order order-204
    S--xC: 201 Created lost in transit
    Note over C: Timeout: unsure if order was created
```

Because the client **cannot determine for sure what happened solely from a timeout**, automatically resending `POST` could create another order. Handle it more safely by:

1. **Explicit timeouts** for connecting and waiting for responses; never wait indefinitely.
2. **Error classification:** was there an HTTP `4xx/5xx` response or an error with no response? Business errors and transport errors require different handling.
3. **Conditional retries:** favor methods with idempotent semantics; for writes, use an idempotency key if supported by the server or look up status by request ID.
4. **Backoff and jitter:** cap retry attempts and space out attempts so you do not cause load storms.
5. **Transaction tracking:** use request IDs, trace IDs, order IDs, and logs with sensitive info masked to correlate across systems.

`GET`, `HEAD`, `PUT`, and `DELETE` have idempotent semantics at the method level, while `POST` and `PATCH` are **not guaranteed** idempotent by default. Idempotency does not mean every response has the same status; for example, `DELETE` may return `204` and then `404` once the resource is deleted.

## 13. Responsibility and Security Boundaries Between Client and Server

In HTTP integration, **the client is not an authoritative source of business data**, even when the UI is controlled by the same development team. Users or intermediary software can alter method, body, headers, and parameters.

| Client responsibility | Server responsibility |
|---|---|
| Send requests with correct URL, method, schema, and headers per contract. | Validate requests, enforce size limits, parse data safely, and authenticate. |
| Manage credentials securely; do not place secrets in URLs/logs. | Authorize by resource and action for each request. |
| Display state according to the response; do not assume success. | Return consistent status codes and error schemas with enough detail for the client to handle. |
| Set timeouts, handle errors, retry under proper conditions. | Design deduplication and business consistency for operations that need them. |
| Cache data only per published policy. | Provide appropriate cache policies, especially for responses containing personal info. |

**HTTPS** protects messages on hops protected by TLS/QUIC, but does not automatically verify a user's business role. `Authorization` may carry a Bearer token, yet the server must still verify permissions, token expiration, and scope according to the authentication system.

In browsers, **CORS** governs whether JavaScript on one origin is allowed to read responses from another origin. CORS is not an API authentication or authorization mechanism; a call whose response is blocked from reading by the browser may still have reached the server. Standard backend-to-backend communication is not constrained by browser CORS mechanisms, though it still requires its own security.

## 14. Practice Observing Client and Server with curl

The commands below illustrate observing HTTP. The domain `api.shop.example` is a **hypothetical documentation address**, and `<access-token>` is a placeholder; when practicing for real, replace them with an authorized API/test environment.

### 14.1. View Both Response Headers and Body

```bash
curl -i 'https://api.shop.example/v1/products/P-42?view=inventory' \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <access-token>'
```

`-i` lets you observe the status line and headers, followed by the body (if any). Look for `Content-Type`, `Cache-Control`, `ETag`, and check whether the status is in the `2xx` group.

### 14.2. Observe Connection and Path

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` shows extensive details about the connection, TLS, protocol, and request/response headers. Verbose output can expose tokens or cookies; mask credentials and personal data before sharing logs.

### 14.3. Send a Request with a Body

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: create-order-demo-204' \
  --data '{"sku":"P-42","quantity":2}'
```

The `--data` option causes `curl` to send `POST` by default. The tool automatically handles transport details such as setting body length when appropriate. Do not run this command repeatedly against a production API without understanding order-creation rules and idempotency.

### 14.4. Read a Conditional Request

```bash
curl -i 'https://api.shop.example/v1/products/P-42?view=inventory' \
  -H 'If-None-Match: "p42-v5"'
```

If the server evaluates that the ETag still matches the selected representation, the response may be `304` with no body. This command only illustrates the protocol mechanism; not every server implements ETag.

### 14.5. Questions to Ask When Reading a Message

1. **Who is the client and who is the server for this call?** Is there a gateway or downstream call causing roles to switch?
2. **Which resource does the request target, and with what method?** Are URL, path, query, and `Host` header consistent?
3. **Does the request have a body?** If so, do `Content-Type` and the schema match the contract?
4. **Was a response received?** If so, what is the status, is there a body, and does the body match `Content-Type`?
5. **Are other conditions affecting it?** Do caching, redirects, format selection, access permissions, timeouts, or retries affect the result?

## 15. Applied Exercises and Suggested Answers

### Exercise 1 — Role Switching

Backend A receives `GET /profile/7` from a mobile app, and then calls `GET /users/7` on backend B. Is A a client or a server?

**Answer:** A is a server to the mobile app and simultaneously a client of B. Each request has its own response.

### Exercise 2 — Reading Headers

A client sends `POST` with `Content-Type: application/json` and `Accept: application/xml`. What format is the client sending data in, and what format does it want to receive?

**Answer:** The request body is JSON; the client prefers an XML response. If the server cannot return the format the client accepts, `406` may be appropriate. If the server does not support the submitted body format, `415` may be appropriate.

### Exercise 3 — Reading Status/Body

The server returns `204 No Content`. The client attempts to parse a JSON body and throws an error. Where is the mistake?

**Answer:** The client must not expect a body on `204`. Handle the status before deciding whether to parse a body.

### Exercise 4 — Order Creation Timeout

The client sends `POST /orders`, times out, and receives no response. Can we conclude the server has not created the order?

**Answer:** No. The response could have been lost after the server already created the order. Use an idempotency key per contract or query status before retrying.

### Exercise 5 — Caching and Redirects

The client receives `304 Not Modified` and tries to read a new URL from `Location` as if it received `307`. Where is the mistake?

**Answer:** `304` validates a cached representation and is not a redirect; `307` is a temporary redirect that preserves method and body when followed.

### Exercise 6 — Connections and Versions

Are two HTTP/2 requests running on the same TCP connection just one request?

**Answer:** No. HTTP/2 supports multiple streams that are independent in request–response semantics on the same connection. Sharing a connection does not mean sharing a transaction.

## 16. Checklist When Designing Client–Server Communication

| Question to settle | Consequence if overlooked |
|---|---|
| Who initiates the request and which server is responsible? | Calling the wrong endpoint or unclear data ownership. |
| Do URL/method/query accurately describe intent? | Unintended business effects; caching/retries become unsafe. |
| Are headers and body schema agreed upon? | `400`, `415`, `406`, or incorrect data parsing. |
| Are success, error, and bodyless response cases defined? | Client cannot interpret state or errors. |
| Are caching, redirect, and content negotiation policies clear? | Stale data, following wrong target, or incompatible representation variants. |
| Are timeouts, retries, and write deduplication in place? | Duplicate operations, service overload, ambiguous outcomes after network errors. |
| Are credentials, authorization, logs, and traces controlled? | Data leaks, unauthorized access, or hard-to-investigate errors. |

**Key takeaway:** in HTTP, **the client is the party initiating a request; the server is the party interpreting the request and generating a response**. Those roles change per call, even when the same service both receives requests and calls other services. A message is not just JSON: you must read the method, request target, status code, headers, body, and transport conditions. Grasping the structure and two-sided responsibilities is foundational to accurately understanding the entire HTTP request–response journey, handling caching/redirects/content negotiation, and avoiding mistakes when connections or transport fail.
