# Distinguishing standard method semantics from application implementation

**An HTTP method conveys the client's intent under protocol semantics, whereas the application decides how to fulfill that intent for its resources and business logic.** These two layers are closely related yet not identical. For example, `DELETE /documents/guide` asks to remove the URI's association with its current functionality; the server may delete a record, mark a soft delete, store a tombstone, or enqueue a job. Conversely, if an application lets `GET /orders/42/cancel` actually cancel an order, it places a write action behind a method standardized as **safe**, rather than "redefining GET" in an HTTP-compatible way.

In REST APIs, a common mental trap is translating methods into database operations: GET = SELECT, POST = INSERT, PUT = UPDATE, PATCH = UPDATE some columns, DELETE = SQL DELETE. That mapping can aid initial intuition yet **is not HTTP's definition**. A POST can create a resource, submit data to a workflow, execute a calculation, or issue a business command. A PUT can **create at the target URI** or replace current state. A DELETE makes no commitment to physically erase data. And status codes, headers, and request targets must be read alongside the method to understand what happened.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Per module goals, we trace the request-response journey through URL, method, status codes, request/response headers, body, HTTP/1.1–HTTP/3, and connections; while analyzing caching, redirects, content negotiation, and transport errors. The goal is not memorizing method names, but **evaluating whether an API implementation honors HTTP's contract or merely happens to run inside a framework**.

After this lesson, you will be able to:

- Distinguish **standard semantics**, **origin server implementation freedom**, **specific API contracts**, and **non-compliant behavior**.
- Explain each common method without equating it to CRUD or database statements.
- Read **method + URI + headers + body + status** as a complete contract, rather than guessing meaning from a path or JSON body alone.
- Spot flaws such as **side-effecting GET**, **cumulative PUT**, **non-atomic PATCH**, **assumed cascading DELETE**, or **OPTIONS confused with CORS authorization**.
- Analyze safe, idempotent, cacheable, preconditions, redirects, and retries from standards, while knowing which parts require business documentation.
- Write and test Java clients/servers and use cURL to inspect protocol traffic on the wire.

## 1. Four layers of meaning to separate when reading an API

When calling `PUT /profiles/u42`, at least four layers must be distinguished:

| Layer | Question | Who defines it? | Example |
|---|---|---|---|
| **HTTP semantics** | What kind of effect on the target resource does this method request? | HTTP RFCs and standard extensions | PUT creates/replaces state at target URI |
| **Resource semantics** | What resource does URI `/profiles/u42` represent? | Origin server and API docs | Profile of user `u42` |
| **Application contract** | What are the exact body, validation, permissions, errors, and side effects? | API/business design | Requires `displayName`, disallows editing `role` |
| **Implementation** | Which DB, transaction, queue, cache, or service executes it on the server? | Dev team, infrastructure | SQL UPDATE, outbox event, Redis invalidation |

**The HTTP standard does not force servers to use Spring, JAX-RS, SQL, or any specific database.** Conversely, having framework annotations like `@GetMapping` or `@PostMapping` does not grant an application license to break protocol expectations relied upon by clients, proxies, caches, browsers, and crawlers.

### Example: one DELETE, multiple valid storage strategies

```http
DELETE /documents/guide HTTP/1.1
Host: api.example.com
If-Match: "doc-v7"

```

All of these can be valid internal implementations if permitted by the resource contract:

```text
Option A: DELETE the record in the database and return 204.
Option B: UPDATE documents SET deleted_at = ... then return 204.
Option C: Remove URI route mapping, keep file in archive storage, return 204.
Option D: Enqueue deletion request, return 202 and job URI.
Option E: Reject deletion due to business dependencies, return 409.
```

These approaches differ in mechanism and potential outcomes, yet none can be deduced solely from the `DELETE` keyword. **The application is responsible for documenting and enforcing exact consequences**: whether users can still view via another URI, how long data is retained, whether it is restorable, and whether related items cascade.

### Counterexample: code that runs isn't necessarily right for the method

A controller might be written as:

```java
// Counterexample: a read request mutates an order.
@GetMapping("/orders/{id}/cancel")
public String cancel(@PathVariable String id) {
    orderService.cancel(id);
    return "cancelled";
}
```

The framework can still run this handler and return `200 OK`. Yet **a client sending GET is standardized as requesting a read (safe)**. This implementation placed a write operation behind GET, letting link previews, crawlers, or browser prefetching accidentally cancel orders. **Running without throwing errors is not synonymous with complying with HTTP semantics.**

## 2. What does HTTP standardize — and what does it not?

HTTP Semantics (RFC 9110) defines standard methods such as **GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS, and TRACE**, safe/idempotent properties, status/header rules, request targets, and protocol consequences that clients and servers must respect. **PATCH** is defined in RFC 5789, with patch-document application semantics and atomicity requirements.

Conversely, the standard does not prescribe:

- Which URIs in an app are `/orders`, `/customers`, or `/approve`.
- Business rules for placing orders, canceling tickets, deleting accounts, computing taxes, or managing inventory.
- Which fields a client can edit and the exact validation rules for each resource.
- That every POST must insert a row, every PUT must update a row, or every DELETE must physically purge.
- A universal error JSON structure for all APIs; `application/problem+json` is a standardized format, though choosing to use it belongs to the contract.
- Database engines, message brokers, transaction models, or internal versioning mechanisms.
- That every `200` response carries JSON or every `201` shares the same structure.

In other words, **HTTP standardizes communication intent and wire-level constraints**, without replacing business API documentation.

### 2.1. Method names are protocol tokens, not Java function names

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"customerId":"u42","sku":"KB-01"}
```

Here:

- `POST` is the method on the HTTP request line.
- `/orders` is the request target, defined by the origin server.
- `Content-Type` describes the request content type.
- The JSON body is the data the target resource is asked to process.

No RFC rule guarantees server code calls `orderRepository.save(...)`; the application might validate rules, enqueue work, reject with `409`, or run another workflow.

### 2.2. Path names do not alter method semantics

```text
GET /orders/42?operation=cancel
POST /orders/42/cancellations
DELETE /orders/42
PATCH /orders/42
```

Although all four URIs relate to "order 42," they **do not mean the same thing**. `GET ...operation=cancel` violates safe semantics if it cancels; `POST .../cancellations` can express submitting a cancellation request; `PATCH ...` can express transitioning state via a patch document; `DELETE /orders/42` requests disassociating the target resource from its current functionality, not necessarily meaning business cancellation by default.

Conversely, **a verb inside a path does not prove a violation**: `GET /documentation/how-to-delete` merely reading a deletion guide can be completely safe. The criterion is the **requested and executed effect**, not path wording.

## 3. Table distinguishing standard semantics from typical application implementations

| Method | Standard semantics | Valid implementations that may vary | Common misunderstandings/misimplementations |
|---|---|---|---|
| **GET** | Retrieve a resource representation | Read DB, aggregate data, write access logs, read cache | Charging payment/deleting/canceling on GET |
| **HEAD** | Response metadata matching GET, no response content | Optimize by skipping large body generation | Using HEAD as "mark-read" command, sending a body |
| **POST** | Ask target resource to process request content per its semantics | Create resource, submit form, start job, run command | Claiming POST **always** means INSERT/create, blindly retrying without deduplication |
| **PUT** | Create/replace target state per sent representation | Create at client-chosen URI, replace resource, update index | Using PUT as a per-call increment command or unclear partial merge |
| **PATCH** | Apply set of changes from patch document | JSON Patch, Merge Patch, custom format | Treating any JSON as merge by default; leaving partial state on error |
| **DELETE** | Remove association between target resource and current functionality | Hard delete, soft delete, archival, queued deletion | Guaranteeing backup/cascade/permanent purge from method name alone |
| **OPTIONS** | Query communication options for resource/server | Return Allow, Accept-Patch, metadata, handle CORS preflight | Thinking OPTIONS grants permission to invoke methods in Allow |
| **TRACE** | Echo back received request message for diagnostics | Enabled in labs or disabled for security | Using as traceroute, sending tokens to test echoing |
| **CONNECT** | Ask proxy to establish tunnel to host:port | Forward proxy opens tunnel to HTTPS origin | Treating CONNECT as page GET or assuming automatic TLS |

**"May vary in implementation" is not permission to break the method.** Applications control resources, validation, and reasonable side effects, yet must uphold the guarantees relied upon by clients, intermediaries, and user agents.

## 4. GET: reading a representation vs. demanding the server write nothing

`GET` is **safe and idempotent**. The client asks for a representation, not a business state change. Origin may still write logs, metrics, warm caches, or compute data to build the response.

Valid example:

```http
GET /catalog/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-v8"
Cache-Control: public, max-age=60

{"id":42,"name":"Keyboard","stock":8}
```

The application may execute:

```text
Read product record
Build JSON representation
Write access log (operational side effect)
Cache representation per policy
Return 200 + body
```

Standard semantics are **not** broken simply because an access log is written. Yet if the server uses GET to **deduct stock**, **mark a payment received**, or **confirm an order**, that write is an effect the client never expected from a read request.

### 4.1. Do not "fix" a side-effecting GET by changing the status code

A GET that cancels an order and returns `204` or `302` is still a GET violating safety. An empty body or redirect does not erase the business mutation that occurred.

Antipattern example:

```http
GET /orders/42/cancel HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content

```

If the server cancelled the order, this design violates GET semantics despite returning no body. **Writes must use an appropriate unsafe method, along with authentication, authorization, and CSRF protection as needed.**

### 4.2. Query parameters can specify read options or a business command

`GET /products?sort=price` can be safe because it only alters representation selection. `GET /accounts/42?do=delete` **is not safe if the server performs deletion**. RFC 9110 requires resource owners to prevent unsafe actions when action-bearing URI parameters are accessed with a safe method.

**Query field names have no authority to redefine a method**; the server must enforce proper execution.

## 5. HEAD: matches GET without sending response content

`HEAD` requests response metadata matching GET **without response content**. Servers may optimize by computing metadata without building the body, provided semantics and fields stay consistent.

```http
HEAD /manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v9"

```

`Content-Length: 5242880` describes the corresponding GET body size, not that HEAD sent 5 MiB of PDF. Servers may omit certain fields determinable only when generating dynamic bodies within HEAD rules; this **does not mean arbitrary headers can be omitted**.

Common mistake: a HEAD handler performing an action such as "mark as read" or returning a JSON body. HEAD is standardized as safe, not a hidden write API; clients or proxies can send HEAD automatically to inspect metadata.

## 6. POST: resource-defined processing, not a synonym for CREATE

`POST` asks the target resource to **process request content according to the resource's own semantics**. Creating a resource is a common pattern, **not the whole story**.

### 6.1. Valid contract-driven uses of POST

| Illustrative endpoint | Client requests | Possible outcomes |
|---|---|---|
| `POST /orders` | Submit order creation data | `201 Created` + `Location` of new order |
| `POST /reports` | Request asynchronous report generation | `202 Accepted` + job tracking URI |
| `POST /payments/42/captures` | Request business payment capture | Success, conflict, or error |
| `POST /search` | Submit complex filter to run query | `200 OK` and search results |
| `POST /documents/42/annotations` | Add annotation to document | `201` or other outcome per API |

`POST /search` may **only read the database**, yet HTTP **does not classify POST as safe or idempotent by default**. Properties are defined at the protocol layer even when a specific API executes a read-only task. Never let clients/proxies infer from implementation to apply prefetching/retries as with GET.

### 6.2. Creation POST is not defined by the response body

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 29

{"reason":"customer-request"}
```

Here, the body is application data. **There is no standard rule saying "any JSON object inserts a row."** A `201 Created` response may indicate the created resource URI via `Location`, while body meaning and fields are defined by the API.

If the server returns:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`Location` points to the new resource URI in this response. `Content-Location` (if present) carries different representation semantics; never swap the two headers just because both hold URIs.

### 6.3. Retrying POST requires a deduplication contract

Client sends `POST /orders`, server creates the order, and the response is lost. Resending the same POST can create a second order. **A timeout does not mean the server did not process it**; the application creating a duplicate does not violate POST's default semantics.

An API may support `Idempotency-Key` to recognize identical business intent, yet **that is a mechanism the server must implement and document**, not an intrinsic property of POST or a magic header that "just works" when added arbitrarily.

## 7. PUT: target URI and full state, not arbitrary UPDATEs

`PUT` asks to create or replace the state of the **target resource** with the state defined by the submitted representation. In CRUD thinking, this is often an update, yet **PUT can also create a resource at the chosen URI** if permitted by the server.

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

The server may:

- Return **`201 Created`** if no resource existed at the URI and PUT created it.
- Return **`200 OK`** with a representation/result or **`204 No Content`** after replacing existing resource state.
- Reject with `409 Conflict` if content violates URI constraints.
- Require `If-Match`/`If-None-Match` for version control or create-only semantics per policy.
- Authenticate, authorize, update database and indexes, and emit needed side effects.

Do not interpret PUT as "update just the JSON keys sent and leave other keys unchanged" **unless the API explicitly defines the representation that way**. That is **partial update** thinking, fitting PATCH better. A PUT implementation that silently merges missing fields without clear semantics causes clients to misunderstand final state and idempotency.

### 7.1. Why is "PUT increment by 1" wrong?

```http
PUT /counters/42/increment HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"by":1}
```

If each request bumps the counter from 5 → 6 → 7, repeating the same PUT produces cumulative effects. **HTTP defines PUT as idempotent**; an endpoint using PUT as an "increment" command breaks that semantics.

Two cleaner options:

1. **PUT target state**, e.g., `PUT /counters/42` with `{"value":6}` and a version precondition.
2. **POST a business command**, e.g., `POST /counters/42/increments`, with deduplication where needed.

### 7.2. Can the server transform the representation?

Validation/processing and transformations per application rules are allowed, provided PUT keeps its meaning of setting target state per the submitted representation. RFC 9110 also constrains **validators like `ETag`/`Last-Modified` in successful PUT responses**: the origin **must not send a validator** unless the representation was stored **without content transformation** and the validator reflects the new representation.

Therefore, servers **should not** silently normalize a body and then return an ETag as if it validated the exact bytes the client just sent. In real systems, check standard rules carefully and use GET after PUT if you need the normalized state.

### 7.3. Content-Range in PUT is not standard patching

Clients must never assume `PUT` with `Content-Range` updates part of a resource. RFC 9110 requires servers to reject PUT with `Content-Range` as an incomplete replacement (with `400 Bad Request`). For partial updates, use PATCH with an agreed format or another business mechanism.

## 8. PATCH: patch documents are a contract, not "every JSON merges"

`PATCH` (RFC 5789) asks the origin to apply **the set of changes described in the request content**. The patch document format determines how each change is interpreted.

Two common formats:

| Media type | Body | Primary rules |
|---|---|---|
| `application/json-patch+json` | Array of `op/path/value` ops | RFC 6902: `add`, `remove`, `replace`, `move`, `copy`, `test` |
| `application/merge-patch+json` | Structured JSON document | RFC 7396: omitted fields kept, `null` deletes key, arrays replaced whole |

JSON Patch:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
Content-Length: 55

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

JSON Merge Patch:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"displayName":"Linh"}
```

**Swapping only the `Content-Type` header does not make the two bodies equivalent.** A server might support only one format, or a custom published patch rule set. `415 Unsupported Media Type` typically signals an unaccepted body media type; `422 Unprocessable Content` can signal a syntactically valid patch that cannot be applied under API semantics.

### 8.1. Atomicity is PATCH's obligation, not an optional framework feature

RFC 5789 requires servers to **apply the entire patch atomically**. If an intermediate operation fails, the request must leave no partial state behind; a concurrent GET must never see a half-updated representation.

```json
[
  {"op":"replace","path":"/name","value":"Linh"},
  {"op":"remove","path":"/fieldNotFound"}
]
```

If `remove` cannot execute because the path is absent, the server must not leave only the `name` change applied. ORM/database transactions or rollback mechanisms must preserve atomicity, even across multiple records.

### 8.2. PATCH is not idempotent by default

`replace` with a fixed value may not accumulate changes on repetition, whereas `add /items/-` can insert two items across two identical requests. **Single-request atomicity differs from multi-request idempotency.** Clients must not automatically retry cumulative PATCHes when a response is lost.

## 9. DELETE: removing URI association, not necessarily purging all physical copies

Under RFC 9110, `DELETE` requests **removing the association between the target resource and its current functionality**. The server may implement hard delete, soft delete, archival, tombstone, or asynchronous deletion depending on contract and data policy.

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com
If-Match: "document-v7"

```

Several valid possible responses:

| Status | What it may reflect | What cannot be inferred |
|---|---|---|
| `200 OK` | Deletion executed with content describing outcome | Backups/physical replicas were purged |
| `202 Accepted` | Request accepted for later processing | Task already finished |
| `204 No Content` | Deletion executed, no extra content needed | All related URIs disappeared |
| `404 Not Found` | Target resource not found/not disclosed | That an earlier DELETE definitely succeeded |
| `409 Conflict` | Conflicts with current state or dependencies | How HTTP defines cascading |
| `410 Gone` | Resource known absent, likely permanently | Physical data was destroyed |
| `412 Precondition Failed` | `If-Match` no longer matched | That the first attempt before timeout definitely failed |

**DELETE is idempotent in intended effect**, yet the first call can return `204` and the second `404`. If a resource is recreated at the same URI in between, an unconditional DELETE retry can wipe the new resource: idempotency does not replace preconditions, versions, and reconciliation.

Never assume deleting a folder automatically deletes all child files. Cascading and retention policies must be explicitly published by the API.

## 10. OPTIONS, TRACE, and CONNECT: protocol methods, not CRUD

### 10.1. OPTIONS and Allow

`OPTIONS /profiles/u42` queries communication options for the resource:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

`Allow` lists methods currently supported by the resource, **granting no permissions** to the caller. `Accept-Patch` advertises accepted patch media types if supplied. In `405 Method Not Allowed`, the origin server must send `Allow`; in successful OPTIONS responses, `Allow` is helpful yet not always mandatory.

`OPTIONS * HTTP/1.1` queries the server in general, differing from `OPTIONS /profiles/u42` and never enumerating all URIs.

### 10.2. CORS preflight is a specialized use of OPTIONS

A browser may send:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

The preflight response may carry `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`. **`Allow` does not replace `Access-Control-Allow-Methods`**: the two mechanisms answer different questions. A successful preflight does not prove the actual PATCH will pass authorization, validation, or `If-Match`.

### 10.3. TRACE: message echo, not traceroute

`TRACE` requests an application-level loop-back of the received request, optionally returning `message/http` content when supported. Clients must not generate request content or intentionally put credentials/sensitive headers into TRACE; many servers disable it for security. `Max-Forwards` caps intermediary hops for TRACE/OPTIONS, not IP hops.

### 10.4. CONNECT: proxy tunnel, not a URI GET

`CONNECT docs.example.org:443 HTTP/1.1` sent to a forward proxy requests a tunnel to `host:port`. Once the proxy returns `2xx` success, subsequent bytes on an HTTP/1.1 connection belong to the tunnel rather than ordinary response content. The client can then perform a TLS handshake and send GET/POST to the origin **inside the tunnel**. HTTP/2 and HTTP/3 proxy implementations use different streams and framing without turning CONNECT into a CRUD endpoint.

## 11. Body and headers: methods cannot be redefined by arbitrary JSON

An HTTP request has a method, target, header fields, and optional content. **Having a body does not automatically mean the request is POST**, and `Content-Type: application/json` does not dictate what the resource will do with that JSON.

| Method | Request content has general HTTP semantics? | Notes |
|---|---|---|
| GET | **No** | GET body has no general meaning; must not alter request target/intent |
| HEAD | **No** | HEAD body has no general meaning; response has no content |
| POST | **Yes, per target resource's processing semantics** | Body may be JSON, form, multipart, or another type |
| PUT | **Yes** | Representation of target state per contract |
| PATCH | **Yes** | Patch document per agreed media type |
| DELETE | **No general semantics for request content** | Do not send body unless explicitly agreed and compatible |
| OPTIONS | No general body semantics | If sending content per extension, include valid `Content-Type` |
| TRACE | **Client must not generate content** | Avoid sensitive headers |
| CONNECT | Regular request establishes tunnel | Tunnel bytes after successful CONNECT differ from request body |

In particular, GET/HEAD/DELETE request content can trigger rejections by implementations due to **lack of general semantics and request-smuggling risks**. If an app uses a custom contract for a DELETE body, document it, verify proxies/gateways, and do not assume universal HTTP client compatibility.

### 11.1. Content-Type differs from Accept

```http
POST /documents HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/problem+json

{"title":"Guide"}
```

Here:

- `Content-Type`: the body **sent by the client** is JSON.
- `Accept`: the client prefers responses in **`application/problem+json`** if supported and appropriate (e.g., error cases); this does not command the server to return an error.
- `Content-Language`, `Accept-Language`, `Content-Encoding`, `Accept-Encoding`, and `Vary` can also participate in representation/negotiation.
- `415 Unsupported Media Type`: server rejects request content media type.
- `406 Not Acceptable`: server cannot provide a response representation matching negotiation when applicable.

**HTTP does not force all resources to share one JSON schema.** Contracts must document bodies, media types, validation, statuses, and error schemas for each endpoint.

## 12. Status codes report outcomes, without proving implementation details

| Status | Protocol meaning to read | What cannot be inferred |
|---|---|---|
| `200 OK` | Request succeeded per method semantics; response may have content | That GET had no side effects, or POST created a new resource |
| `201 Created` | Created one or more new resources | That SQL INSERT ran or resource lives under `/collection` |
| `202 Accepted` | Request accepted for processing yet unfinished | That the job will ultimately succeed |
| `204 No Content` | Succeeded, no response content | No server changes occurred, or data was physically purged |
| `301/302/303/307/308` | Redirect per each status's rules | That all redirects preserve method/body |
| `304 Not Modified` | Conditional GET/HEAD allows reusing stored representation | That the server sent a new body |
| `400 Bad Request` | Request syntax/validity error | That every business error must be 400 |
| `401 Unauthorized` | Missing or invalid authentication info | That caller can invoke method just because Allow lists it |
| `403 Forbidden` | Server understands yet refuses request | That resource does not exist |
| `404 Not Found` | Resource not found / not disclosed | That an earlier request succeeded in deleting |
| `405 Method Not Allowed` | Method recognized yet unsupported by target resource | That server does not understand the method |
| `409 Conflict` | Request conflicts with current state | `If-Match` failure (normally `412`) |
| `412 Precondition Failed` | HTTP precondition like `If-Match` failed | That an initial pre-timeout request never succeeded |
| `415 Unsupported Media Type` | Request media type rejected | That JSON must be used |
| `422 Unprocessable Content` | Syntax understood yet content instructions unprocessable | That method does not exist |
| `428 Precondition Required` | Server requires preconditions | That all servers enforce `If-Match` |
| `429 Too Many Requests` | Rate limit | That retrying POST after waiting is harmless |
| `501 Not Implemented` | Server lacks capability to handle method | That only this resource disallows it (usually `405`) |

**Status reports the outcome**, not a database transaction log. A server may write to the DB and then error while building the response; receiving `500`/`502`/`504` or timing out does not prove rollback.

### 12.1. Location and Content-Location serve different roles

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`Location` in `201` typically identifies the newly created resource. With `303`, `Location` specifies the URI the client should fetch via GET to view results. `Content-Location` identifies the URI of the transferred representation, playing a key role in certain POST/PATCH caching rules. **Never swap these two headers** merely because both can contain URIs.

### 12.2. Allow is not authorization

`HTTP/1.1 405 Method Not Allowed` requires `Allow` listing methods supported by the resource. An `OPTIONS` response may also include `Allow`. Yet even if `Allow` lists DELETE, a DELETE request from an unauthorized caller can still get `403`. HTTP method capability differs from authorization.

## 13. Safe, idempotent, and cacheable: standard properties vs. implementation results

Three easily conflated properties:

- **Safe**: the client does not intentionally request a business state change.
- **Idempotent**: repeating identical requests has the same requested effect as a single request.
- **Cacheable**: semantics permit storing and reusing responses under caching rules.

| Method | Safe | Idempotent | Response cacheable in HTTP |
|---|---|---|---|
| GET | Yes | Yes | Yes, when conditions met |
| HEAD | Yes | Yes | Yes, when conditions met |
| POST | No | Not by default | Under specific conditions |
| PUT | No | Yes | No |
| PATCH | No | Not by default | Specific exception per RFC 5789 |
| DELETE | No | Yes | No |
| OPTIONS | Yes | Yes | No; browser CORS preflight cache is separate |
| TRACE | Yes | Yes | No |
| CONNECT | No | Not by default | No |

**Different implementations do not alter method definitions**. A read-only POST is still not classified as safe by HTTP. A data-updating PUT remains idempotent in intent even if responses return `201` then `204`. A GET that silently deducts stock is a GET **violating safety**, not "GET becoming a standard unsafe method."

### 13.1. Idempotent does not mean identical responses

```text
PUT /documents/guide with the same representation:
  Attempt 1: 201 Created
  Attempt 2: 204 No Content

DELETE /documents/guide:
  Attempt 1: 204 No Content
  Attempt 2: 404 Not Found
```

Responses may vary while the intended effect stays idempotent. The server may also log audits on each call; the standard does not promise eliminating unintended side effects.

### 13.2. Never blindly assume every GET response is reusable

GET/HEAD have caching semantics, yet `Cache-Control: no-store` can forbid storage, `private` restricts shared caches, `Vary` splits representations, and caches must honor status/freshness/authorization. POST/PATCH have special cache rules requiring explicit freshness and `Content-Location` matching target URI, allowing stored representations to serve subsequent GET/HEAD—**never automatically answering a repeated POST/PATCH**.

## 14. Caching and unsafe methods: implementations can serve stale data despite right methods

A common scenario: GET returns cached data, PUT modifies the resource, and GET still sees old data.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as CDN Cache
    participant O as Origin
    C->>K: GET /products/42
    K->>O: GET /products/42
    O-->>K: 200 + Cache-Control + ETag "v7"
    K-->>C: 200 + body v7
    C->>O: PUT /products/42 (bypasses CDN)
    O-->>C: 204 No Content
    C->>K: GET /products/42
    K-->>C: 200 + body v7 likely still fresh
    Note over K: Never saw PUT, does not know to purge
```

Under RFC 9111, a cache observing a non-error response to an **unsafe request method** must invalidate stored responses associated with the target URI per rules. **Yet a cache cannot auto-invalidate a write it never observed or wasn't notified about.**

Distinguish clearly:

- **Semantically accurate PUT**: origin updated the resource as requested.
- **Multi-tier cache implementation**: CDN has not received a purge and keeps the old GET copy.
- **Solution**: route writes through appropriate cache layers, implement invalidation/tag-key purges, use versioned URLs, or pick explicit TTLs.
- **Wrong claim**: saying "PUT stopped being idempotent because the CDN returned stale data"—that is a consistency/caching issue, not PUT's definition.

## 15. Content negotiation: one URI can have multiple valid representations

A GET resource can return JSON or HTML, Vietnamese or English, compressed or uncompressed depending on request headers. The **server selects the representation** based on capabilities and policy; the method remains GET.

```http
GET /catalog/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Cache-Control: public, max-age=60

{"id":42,"name":"Bàn phím"}
```

Meaning:

- `Accept` states the client's preferred response media type.
- `Accept-Language` states language preference.
- `Content-Type` and `Content-Language` describe the actual representation.
- `Vary` tells caches which request headers influenced representation selection.
- `Cache-Control` guides caching, **without altering GET semantics**.

An application can build multiple representations from a single DB record. That is a valid implementation. Yet **if the body contains personal data**, `Vary` by language alone is insufficient protection: enforce authorization, cache policies, and accurate cache keys.

## 16. Redirects: 3xx are HTTP rules, not license to change business behavior

Each redirect status carries method rules:

| Status | Key note for the follow-up request |
|---|---|
| `301 Moved Permanently` | URI moved permanently; historical compatibility exception for POST under HTTP rules |
| `302 Found` | Temporary redirect; some clients historically switch POST to GET |
| `303 See Other` | Client retrieves another URI, typically via GET, to view outcome |
| `307 Temporary Redirect` | **Must not change method** when following |
| `308 Permanent Redirect` | **Must not change method** when following |

### 16.1. POST/Redirect/GET separates write command from viewing outcome

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 OK + order representation
    Note over C: Refreshing GET page does not create a new order
```

**PRG** aligns well with method semantics: POST creates the order, GET reads the order. It **does not guarantee** duplicate-submission defense before receiving `303`; critical operations need idempotency keys or transaction reconciliation per contract.

### 16.2. Do not assume "redirects make requests safe"

If a client follows `307/308` after POST/PATCH/DELETE, the method stays preserved, yet **the target URI can change**. The client must check the new origin, credentials, and body replayability. Redirects never turn a write method into safe and do not prove the original request wasn't processed.

## 17. Version preconditions: If-Match, ETag, and lost-update vulnerabilities

Even semantically accurate, idempotent PUT/DELETE can **overwrite or delete someone else's newer state** if the client acts on stale data. HTTP provides preconditions to reduce this risk.

### 17.1. If-Match on PUT

```http
GET /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
ETag: "profile-v7"
Content-Type: application/json

{"displayName":"Lan","timezone":"UTC"}
```

The client only wants to replace **the exact version it read**:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
If-Match: "profile-v7"
Content-Type: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

If someone else updated the resource to v8, the server can return `412 Precondition Failed` without executing PUT. **`If-Match` uses strong comparison**, so weak ETags like `W/"profile-v7"` do not satisfy this condition.

### 17.2. If-None-Match: * creates only when absent

```http
PUT /documents/my-guide HTTP/1.1
Host: api.example.com
If-None-Match: *
Content-Type: application/json

{"title":"My guide"}
```

If the resource has no current representation and the API allows PUT creation, the server can return `201 Created`. If it already exists, `412` is normal. **This is an HTTP precondition, not a command to "generate a new ID each time."**

### 17.3. Preconditions and concurrency belong to protocol, yet policy belongs to the API

HTTP defines `If-Match`, `If-None-Match`, `ETag`, and precondition statuses. Yet the API decides:

- Must clients send `If-Match` on edits/deletes?
- Does it return `428 Precondition Required` when omitted?
- Which resources allow creation via PUT?
- Should clients reconcile business state on `412`?
- Are operation IDs or idempotency keys stored to curb duplicate updates?

Using preconditions does not replace server-side transactions, permission checks, and consistent race handling.

## 18. Transport errors do not change method semantics

A client sends a request, the server commits, and the connection drops before the response arrives. This causes flawed retry decisions.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Origin
    C->>G: POST /orders
    G->>S: Forward POST
    Note over S: Order created and committed
    S--xG: Response lost
    G-->>C: 504 Gateway Timeout or connection dropped
    Note over C: Cannot yet know whether order was created
```

Interpret accurately:

1. **Timeout/TLS/DNS before response**: the client may have received no HTTP status code.
2. **`502/504` from gateway**: that is a gateway HTTP status; it does not prove the origin rolled back.
3. **POST/PATCH not idempotent by default**: never retry blindly when duplicate commands are a risk.
4. **PUT/DELETE idempotent by method**: retries can help after communication errors, subject to concurrency, URI reuse, and preconditions.
5. **Correct method handling at server** does not automatically guarantee exactly-once across DB, queues, email, or payments.
6. **`201/202/204` responses mean different things**: `202` means accepted for processing, not that the task completed.

**Retry policy is the responsibility of client and API contract**, not a blanket `catch (IOException)` loop ignoring method and status.

### 18.1. Idempotency keys are an application mechanism, not converting POST to PUT

Some APIs support:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-42-abc

{"customerId":"u42","sku":"KB-01"}
```

The server can use the key to recognize identical intent and avoid duplicate orders, provided the contract defines scope, TTL, payload matching, concurrency handling, and response replay. **A client adding an arbitrary header creates no guarantee if the server does not implement it.** The wire method remains POST and is not automatically deemed idempotent by HTTP.

## 19. Framework routing and method override: application layer does not change wire-level HTTP

In Java/Spring, annotations choose which handler receives a request, yet **never turn annotation names into new protocol definitions**.

### 19.1. Counterexample and better alternative

Example never to design:

```java
// Illustration: read handler creates business side effects.
@GetMapping("/orders/{id}/approve")
public String approve(@PathVariable String id) {
    orderService.approve(id);
    return "approved";
}
```

A clearer option:

```java
// Spring-style example: write request expressed via POST.
@PostMapping("/orders/{id}/approvals")
public ResponseEntity<Void> approve(@PathVariable String id) {
    approvalService.requestApproval(id);
    return ResponseEntity.accepted().build();
}
```

`202 Accepted` only fits if the app **accepted the request without completing processing yet**; if approval finishes synchronously, choose `200`/`204` or another accurate status. The snippet only illustrates method routing; it omits full auth, permissions, and transactions.

### 19.2. Frameworks may use method override

In some legacy systems, browser HTML forms only send GET/POST. Frameworks may support a hidden `_method=DELETE` field or `X-HTTP-Method-Override: DELETE` header as an **application convention**.

```http
POST /documents/42 HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

_method=DELETE
```

**The method on the wire is POST**, while middleware **interprets it internally** as DELETE per config. Proxies/caches/gateways must not treat it like a standard DELETE unless aware of the override convention. This impacts CSRF, permission checks, cache invalidation, and logging.

If overrides are needed, tightly restrict where allowed, check permissions, body, origin, and cache effects; for native API clients, always send the real HTTP method directly where possible.

### 19.3. RESTful URLs do not mandate frameworks or DB schemas

`GET /orders/42` and `POST /orders/42/cancellations` are sensible illustrative designs; no RFC mandates plural paths or specific collection names. **Standards constrain method semantics and headers/statuses**, whereas URI/resource models must be designed and clearly published for clients.

## 20. HTTP/1.1, HTTP/2, HTTP/3: transport versions do not change method meaning

| Version | Request transport form | What remains constant |
|---|---|---|
| **HTTP/1.1** | Request line like `GET /orders/42 HTTP/1.1`, headers, and content framing | GET stays safe, PUT stays idempotent, POST follows resource semantics |
| **HTTP/2** | Pseudo-headers `:method`/`:path` and HEADERS/DATA frames across TCP streams | Method and status retain identical HTTP semantics |
| **HTTP/3** | HTTP over QUIC streams/frames | TLS/QUIC do not alter method definitions |

Example pseudo-headers:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /orders/42
accept = application/json
```

Even though HTTP/2 or HTTP/3 transports headers/bodies in frames, servers must honor method intent. **TCP or QUIC retransmissions** are not equivalent to a client creating **a new HTTP request**. Conversely, an HTTP client retrying creates a second request requiring idempotency and possible-commit checks.

### 20.1. Proxies and gateways can alter routing, not arbitrarily alter meaning

A reverse proxy may route requests, terminate TLS, log, filter headers, or return `405`/`403` before reaching origin. If a proxy silently converts GET to POST or strips `If-Match`, it breaks expected semantics/contracts. When debugging, check:

- Which method and URI the client actually sent.
- Which method and URI the proxy/gateway forwarded to origin.
- How preconditions, content negotiation, and `Authorization` were preserved or stripped.
- Whether the response status came from the proxy or origin.
- Whether caches saw write requests and invalidated properly.

## 21. Hands-on with cURL: inspecting the contract instead of guessing from method

`api.example.com` hosts are illustrative only; live endpoints are not implied. **Never run POST/PUT/PATCH/DELETE against production** without test resources and explicit authorization.

### 21.1. GET representation and ETag

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/orders/o42'
```

Responses may include `ETag`, `Cache-Control`, and `Content-Type`. Do not deduce from a JSON response that the server ran a single SQL SELECT or skipped logging.

### 21.2. OPTIONS to query capabilities, not assume permissions

```bash
curl -i -X OPTIONS \
  'https://api.example.com/orders/o42'
```

If the server advertises `Allow`, that lists supported methods, not caller permission. In `405`, `Allow` is mandatory per standard; in successful OPTIONS, not every server lists all methods.

### 21.3. POST an explicit business request

```bash
curl -i -X POST \
  'https://api.example.com/orders/o42/cancellations' \
  -H 'Content-Type: application/json' \
  --data-binary '{"reason":"customer-request"}'
```

This example **does not guarantee cancellation finished**: on `202`, track the job per contract; on `409`, the request may conflict with order status. Never auto-retry POST after timeout without knowing the outcome.

### 21.4. Conditional PUT

```bash
curl -i -X PUT \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'
```

Use `If-Match` only with a valid ETag read earlier, never hardcoded from examples. `412` requires reconciliation; dropping the condition to "force overwrite" risks lost updates.

### 21.5. PATCH with a specific format

```bash
curl -i -X PATCH \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json-patch+json' \
  --data-binary '[{"op":"replace","path":"/displayName","value":"Linh"}]'
```

Do not switch `Content-Type` to `application/merge-patch+json` while still sending a JSON Patch array. Media type and payload semantics must align.

### 21.6. Debugging status, headers, and redirects

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/orders/o42'
```

`-v` prints request/response exchange and connection info; `-i` prints headers. Avoid `-L` by default when diagnosing method/target changes. For writes, inspect `307/308` method preservation and credential policies before following.

Windows PowerShell 5.1 aliases `curl`, so use `curl.exe` for real cURL. `\` line continuations suit Unix shells; PowerShell uses different continuation syntax.

## 22. Java HttpClient: real wire methods and contract-driven status handling

Java 11+ provides `java.net.http.HttpClient`. The method is set explicitly on `HttpRequest`, rather than inferred from application method names.

Example illustrating **GET an order** and **POST a cancellation request** as two distinct operations. Uses a hypothetical host; **do not run on live systems without permission**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class MethodSemanticsExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI orderUri = URI.create("https://api.example.com/orders/o42");

        HttpRequest readOrder = HttpRequest.newBuilder()
                .uri(orderUri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> current = client.send(
                readOrder,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("GET status: " + current.statusCode());
        System.out.println("GET body: " + current.body());
        System.out.println("ETag: " + current.headers()
                .firstValue("ETag").orElse("(absent)"));

        // Separate WRITE intent, must not be placed behind GET.
        String requestJson = "{\"reason\":\"customer-request\"}";
        HttpRequest cancelRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/orders/o42/cancellations"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        requestJson, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> result = client.send(
                    cancelRequest,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            int status = result.statusCode();
            if (status == 201) {
                System.out.println("Created cancellation request/result resource.");
            } else if (status == 202) {
                System.out.println("Request accepted, not yet completed.");
            } else if (status == 200 || status == 204) {
                System.out.println("Succeeded per API contract.");
            } else if (status == 409) {
                System.out.println("Order state conflict.");
            } else {
                System.out.println("Need to handle HTTP status: " + status);
            }
        } catch (IOException ex) {
            System.out.println(
                    "Unclear whether POST was executed; "
                    + "reconcile before retrying.");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.out.println("Thread interrupted; verify operation.");
        }
    }
}
```

**Points to analyze:**

1. `.GET()` selects GET to read a representation; the URL and JSON response do not turn it into an update command.
2. `.POST(...)` selects POST to submit **state-changing business intent**. The server defines "cancellation" as a sub-resource or workflow; HTTP does not dictate that.
3. `201`, `202`, `204` distinguish resource creation, task acceptance, and bodyless completion; clients need the result contract.
4. `Redirect.NEVER` prevents silently forwarding requests to another URI.
5. `IOException` after POST can occur even if the server already processed it. Never retry blindly.
6. `Thread.currentThread().interrupt()` restores the interrupt flag when handling thread interruption.
7. For PATCH in Java 11, use `method("PATCH", BodyPublishers.ofString(...))`; it is distinct from POST and its body must follow a supported patch format.

This example traces the request-response path; it does not assume a real API exists at `api.example.com`, nor does it include full authentication, schema validation, or transactions.

## 23. API design review checklist: what is standard, what is contract?

When evaluating an endpoint, walk through in order:

1. **URI/resource:** Which object does the URI identify? Do multiple URIs point to the same data?
2. **Method on the wire:** Did the client truly send GET/HEAD/POST/PUT/PATCH/DELETE/OPTIONS...? Did a gateway use method override or rewrite?
3. **Standard semantics:** Does this method express reading, setting state, applying a patch, removing an association, or resource-specific content processing?
4. **Safe/idempotent/cacheable:** What may clients/proxies auto-retry, prefetch, or cache under HTTP semantics?
5. **Body contract:** Which `Content-Type` and schema are valid? Do GET/DELETE bodies get interpreted via custom conventions?
6. **Status and response:** Are `200`, `201`, `202`, `204`, `303`, `304`, `409`, `412`, `415`... used appropriately?
7. **Identifying/conditional headers:** Are `Location`, `Content-Location`, `ETag`, `If-Match`, `Allow`, and `Accept-Patch` used with accurate meanings?
8. **Concurrency:** When two clients update the same resource, can lost updates or duplicates occur?
9. **Security:** Are authentication, authorization, CSRF/CORS, tenant isolation, and private-data caching handled separately?
10. **Cache invalidation:** Do caches observe unsafe requests and invalidate matching GETs? Are there extra CDNs or dependent URIs?
11. **Redirects:** Could clients follow `307/308` and replay method/body to a new URI? What is the cross-origin policy?
12. **Transport:** On timeout or `502/504`, does the client have proof the operation did not commit, or is reconciliation required?
13. **Framework/database:** Does implementation accidentally make GET write data or PUT accumulate? Are PATCH transactions atomic?
14. **API documentation:** Are behaviors not defined by RFCs documented transparently?
15. **Testing:** Are there negative tests for side-effecting GETs, POST/PATCH retries, lost updates, stale caches, edit/delete permissions, and disallowed methods?

### Quick rebuttal table

| Statement | Assessment |
|---|---|
| "My server implements GET to cancel orders, so in my API GET is unsafe." | **Wrong under HTTP semantics**: that is a GET handler violating safety |
| "POST always creates a resource." | **Wrong**: POST asks the target resource to process content per resource semantics |
| "PUT only updates; creation must use POST." | **Wrong**: PUT can create at the target URI if permitted |
| "PATCH just needs a JSON object with a few fields." | **Wrong**: requires explicit patch document format and semantics |
| "DELETE 204 proves all backups were erased." | **Wrong**: HTTP does not mandate physical deletion |
| "Allow lists PATCH so anyone can call PATCH." | **Wrong**: capability differs from authorization |
| "I returned 200 for a write GET so HTTP is still valid." | **Wrong**: status cannot fix broken method semantics |
| "POST timed out meaning no order was created." | **Wrong**: the result may have already committed |
| "PUT is idempotent so If-Match isn't needed." | **Wrong**: idempotency does not prevent lost updates |
| "HEAD has no body so the handler can run an approval command." | **Wrong**: HEAD remains safe |
| "OPTIONS preflight is cached so normal HTTP OPTIONS responses are cacheable." | **Wrong**: CORS preflight caching is a separate mechanism |
| "An API not using Spring cannot follow REST/HTTP semantics." | **Wrong**: framework is an implementation choice |
| "Clients can send PATCH with any Content-Type." | **Wrong**: media type defines how the patch document is understood |
| "HTTP/2 `:method=PUT` means something different from HTTP/1.1 PUT." | **Wrong**: methods keep identical semantics across HTTP versions |

## 24. Self-check scenarios

**Scenario 1.** An application writes logs and updates metrics whenever it receives `GET /products/42`. Does GET lose safety?

*Answer:* No. Operational side effects are not business state changes requested by the client. GET retains read semantics.

**Scenario 2.** `GET /payments/42/capture` actually charges funds, yet the server returns `200`. Is this compliant with HTTP semantics?

*Answer:* No. The handler executed a write behind GET, violating safety. Move it to an unsafe method/business contract, enforce permissions, and defend against CSRF.

**Scenario 3.** `POST /search` only queries the database. Does HTTP officially classify POST as safe because the implementation only reads?

*Answer:* No. POST is not safe/idempotent by default at the method layer; a specific endpoint can be read-only without changing the standard definition.

**Scenario 4.** `PUT /documents/my-guide` creates a new resource and returns `201`. Does PUT violate the spec because it wasn't SQL UPDATE?

*Answer:* No. PUT can create a resource at the target URI. HTTP does not map rigidly to SQL UPDATE.

**Scenario 5.** A PUT increments a counter by 1 per call, so repeating it increments by 2. What is wrong?

*Answer:* PUT is defined as idempotent; cumulative command implementation is inappropriate. Use PUT to set the target value or POST an increment command with deduplication if needed.

**Scenario 6.** A JSON Patch has three operations; the last fails yet the server keeps the first two changes applied. Is this compliant?

*Answer:* No. PATCH must be applied atomically under RFC 5789; never leave partial changes applied.

**Scenario 7.** `DELETE /documents/42` succeeds and returns `204`. Can you conclude all backups were destroyed?

*Answer:* No. DELETE removes the target resource's association with its current functionality; retention/soft delete/hard delete are governed by the contract and system.

**Scenario 8.** A server returns `Allow: GET, HEAD, PATCH`, yet an unprivileged user receives `403` on PATCH. Is there a contradiction?

*Answer:* No. `Allow` states the resource supports the method; it does not grant permission to invoke it.

**Scenario 9.** A client sends PATCH with `Content-Type: application/json-patch+json` yet the body is a Merge Patch object. Must the server automatically figure it out?

*Answer:* No. JSON Patch requires a patch document per RFC 6902; the server can reject invalid syntax/body types. Media type and content must match.

**Scenario 10.** A DELETE returns `204` the first time and `404` the next. Did it lose idempotency?

*Answer:* No. Idempotency refers to the intended effect, without requiring identical response statuses.

**Scenario 11.** A client times out after an order-creation POST. Should it immediately retry the same POST to "ensure the order is created"?

*Answer:* Not without idempotency/reconciliation mechanisms. The POST may have committed and a retry would create a duplicate order.

**Scenario 12.** A client receives `202 Accepted` when sending a report-generation POST. Can it announce the report is finished?

*Answer:* No. `202` only states the request was accepted for processing; track the job per contract.

**Scenario 13.** Does `GET /orders/42` over HTTP/3 have different GET semantics than over HTTP/1.1?

*Answer:* No. Versions alter framing/transport without changing method meaning.

**Scenario 14.** A Java framework has `@GetMapping("/orders/{id}/cancel")` and the server actually cancels the order. Does renaming the Java method to `cancelSafe` fix it?

*Answer:* No. You must change the **wire HTTP contract and server logic** so safe requests never run write commands.

**Scenario 15.** An API uses POST with `X-HTTP-Method-Override: DELETE`. Which method does a proxy see on the wire?

*Answer:* POST. Application middleware can interpret it as DELETE under custom agreement, yet caches/proxies do not automatically treat it as a standard DELETE.

**Scenario 16.** `PUT` with `If-Match: "v7"` receives `412` after a timeout on the first call. Can you be certain the first attempt failed?

*Answer:* No. The first attempt may have committed and rotated the ETag; the client must GET/reconcile rather than dropping preconditions to overwrite.

**Scenario 17.** A CDN returns stale GET data after a client PUTs directly to origin. Did PUT become non-idempotent?

*Answer:* No. That is an invalidation gap in a cache that did not observe the write request, separate from the method's properties.

**Scenario 18.** OPTIONS preflight succeeded, yet the actual PATCH returned `401`. Did the preflight approve edit permissions?

*Answer:* No. Preflight checks cross-origin policy, whereas the actual request requires authentication/authorization and validation.

**Scenario 19.** `POST /orders` returns `201 Created` with `Location: /orders/123`. Can you conclude `Content-Location: /orders/123` is definitely also present?

*Answer:* No. `Location` and `Content-Location` are two distinct headers; `Content-Location` cannot be inferred from `Location`.

**Scenario 20.** A server implements soft delete when receiving DELETE. Has the method's meaning been "altered" relative to the RFC?

*Answer:* Not necessarily. If the resource at the URI no longer has its current functionality as requested, soft delete can be a valid implementation; retention/restore policies should be documented.

## 25. Key takeaways

**HTTP methods define protocol-level intent; applications define resources, business constraints, and execution.** A URI, JSON body, or Java annotation cannot rewrite method semantics. **GET/HEAD/OPTIONS/TRACE** are safe; **GET/HEAD/OPTIONS/TRACE/PUT/DELETE** are idempotent; POST/PATCH are not idempotent by default. Cacheability is a distinct property governed by method, status, headers, and storage/reuse rules.

Examples to read accurately:

- **POST is not just for creation**: it asks the target resource to process content per contract.
- **PUT is not just for updating**: it can create or replace state at the target URI and must preserve idempotent intent.
- **PATCH does not mean every JSON auto-merges**: specify the patch document format and enforce atomicity.
- **DELETE does not promise physical deletion**: it asks to remove the target resource's association with its current functionality.
- **OPTIONS/TRACE/CONNECT are not CRUD**: they handle capability discovery, message diagnostics, or tunneling.
- **Status codes do not prove implementation**: `200` cannot cure a side-effecting GET, `202` does not confirm job completion, and `204` does not prove backups were erased.

When designing and diagnosing APIs, separate **what the standard guarantees**, **what the application contract commits to**, and **what code/infrastructure actually executes**. Inspect the complete request-response journey across URL, method, headers, body, status, redirects, caching, content negotiation, and connection errors. Adhering to HTTP semantics enables browsers, proxies, crawlers, caches, and client retries to make sound decisions while keeping implementation flexible across databases, frameworks, queues, and business logic.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9 Method Definitions and Properties](https://www.rfc-editor.org/rfc/rfc9110.html#section-9): method meanings and safe/idempotent/cacheable properties.
- [RFC 9110 — Section 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): read-only intent and responsibility not to place write actions behind safe methods.
- [RFC 9110 — Section 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): intended effect when repeating requests.
- [RFC 9110 — Section 9.3.3 POST](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3), [9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4), [9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5): POST/PUT/DELETE semantics.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): partial change sets and formats.
- [RFC 9110 — Section 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): ETag, If-Match, If-None-Match, and 412.
- [RFC 9110 — Section 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): HTTP outcomes distinct from database/business details.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache semantics and invalidation with unsafe methods.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): preserving method semantics across protocol versions.
- [Fetch Standard — CORS and forbidden methods](https://fetch.spec.whatwg.org/): CORS preflight and browser request method restrictions.
