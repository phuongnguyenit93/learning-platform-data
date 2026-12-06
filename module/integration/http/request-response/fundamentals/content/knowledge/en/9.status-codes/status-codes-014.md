# Choosing Handling Behavior by Status Code, Method, and Specific Contract

When building an HTTP client or API server, a rule like "if `status < 400` succeed, otherwise retry" is **not accurate enough**. `202 Accepted` only means the work was accepted, not confirmed finished; `204 No Content` succeeded yet has no body to parse; `304 Not Modified` instructs reusing a stored representation; `409 Conflict`, `412 Precondition Failed`, and `422 Unprocessable Content` can all reject writes, yet each requires a different fix. Even for the exact same `503 Service Unavailable`, deciding whether to retry a `GET` versus a payment-creating `POST` **cannot be the same**.

This lesson synthesizes how to read HTTP responses across the **Status Codes** chapter of the **HTTP request–response fundamentals** module. The goal is to choose client–server behavior grounded on **three pillars**:

1. **HTTP status code:** What outcome signal did the server/proxy emit?
2. **HTTP method and request:** Did the request intend to retrieve, create, replace, delete, partially update, check metadata, or trigger a task?
3. **Specific API contract:** How does the endpoint specify bodies, headers, redirects, authentication, idempotency, retries, versioning, caching, and business state?

At the same time, every decision must sit inside the complete journey **URL → request method/headers/body → HTTP version/connection → response status/headers/body → cache/redirect/retry**. Examples using the `example.test` domain are illustrative only, not live APIs.

> **Central principle:** **Never derive the next action solely from a status number.** Verify **whether an HTTP response actually arrived**, read **method + headers + body**, and then apply **HTTP rules and the endpoint contract**.

## 1. The Five-Question Decision Model

A reliable HTTP client can ask in order:

| Question | Information to Observe | Why It Matters |
|---|---|---|
| **1. Was a real HTTP response received?** | Status line or `:status`, DNS/TLS/TCP/timeout errors | Without a status, never fabricate `408`/`500`/`504` |
| **2. What was the request sent to do?** | Method, URL, body, safety/idempotency, sent preconditions | Determines retry safety and side effects |
| **3. What does the status code confirm?** | `1xx`, `2xx`, `3xx`, `4xx`, `5xx` and exact code | `202` is unfinished; `304` is not a redirect |
| **4. What next steps do headers/body specify?** | `Location`, `ETag`, `Retry-After`, `WWW-Authenticate`, `Allow`, `Content-Range`, `Content-Type` | Prevents missing info or mis-parsing bodies |
| **5. What specific rules does the endpoint contract define?** | Job monitor, error schema, idempotency key, versioning, rate limits, permissions, cache | HTTP alone does not model every business state |

### High-Level Flowchart

```mermaid
flowchart TD
    A["Send HTTP request"] --> B{"Received response with valid status?"}
    B -->|"No"| C["Transport/policy error: DNS, TLS, timeout, CORS, reset"]
    C --> D{"Are method and operation safe to retry?"}
    B -->|"Yes"| E{"Specific status code?"}
    E -->|"1xx"| F["Interim info; continue protocol"]
    E -->|"2xx"| G["Read completion/acceptance semantics and body"]
    E -->|"3xx"| H["Redirect or cache validation per code"]
    E -->|"4xx"| I["Fix request, auth, preconditions, rate limit..."]
    E -->|"5xx"| J["Identify failing tier, conditional retry"]
    G --> K["Apply method + API contract"]
    H --> K
    I --> K
    J --> K
    D --> K
```

This diagram is an **application-level handling model**, not a mandatory algorithm every HTTP library implements identically. A browser may already have followed redirects, resolved `304`, or enforced CORS before JavaScript ever inspects the response.

## 2. HTTP Method Determines Action Safety

Before reacting to a status, determine **which method** was sent and its potential **side effects**.

| Method | Primary Intent | Safe per HTTP? | Idempotent per HTTP? | Key Note |
|---|---|---|---|---|
| **`GET`** | Retrieve representation/resource | Yes | Yes | Used with caching, conditional requests, and `Range`; never design `GET` to create orders |
| **`HEAD`** | Fetch matching headers without body | Yes | Yes | Regardless of status, response has no content body |
| **`OPTIONS`** | Query communication options/capabilities | Yes | Yes | Common in CORS preflight; does not itself grant permissions |
| **`POST`** | Submit data for target resource to process | No | **Not by default** | May create orders, payments, jobs; guard retries carefully |
| **`PUT`** | Create/replace target resource state | No | Yes | Intended effect of repeats is equivalent; pair with `If-Match` when editing versions |
| **`DELETE`** | Request deletion of target link/resource | No | Yes | First `204`, later `404` can still be idempotent |
| **`PATCH`** | Apply a partial modification set | No | **Not by default** | Idempotency depends on patch format and contract |

**Safe** means the client requests no state change from its own action. **Idempotent** means the intended effect of multiple identical requests matches a single request. They are distinct concepts: `PUT` and `DELETE` are idempotent yet not safe.

### Idempotent Does Not Mean Identical Responses

Example:

```http
DELETE /api/items/42 HTTP/1.1
Host: api.example.test

```

The first call may return `204 No Content`. The second may return `404 Not Found`. The final state remains "item 42 no longer exists," so differing status codes **do not break method idempotency**.

### Method Is Only One Piece of the Contract

Never conclude that **every `POST` creates a resource** or **every `PUT` returns `204`**. `POST /reports/search` may be a complex query endpoint; `POST /orders` may return `201 Created`; `POST /exports` may return `202 Accepted` for async execution. Client behavior depends on the **specific contract**.

## 3. Decision Matrix: Status × Method × Next Step

Use this table when reading logs, designing clients, or reviewing APIs. Choices reflect **common handling patterns**, without overriding specific endpoint contracts.

| Status | Typical Request | Meaning to Preserve | Usually Appropriate Client Action |
|---|---|---|---|
| **`100 Continue`** | `POST`/`PUT` with `Expect: 100-continue` | Server permits continuing to send request body | Send body; wait for final response |
| **`101 Switching Protocols`** | Valid HTTP/1.1 connection upgrade request | Server accepts protocol switch | Switch to negotiated protocol |
| **`103 Early Hints`** | Page `GET` | Hints resources eligible for early loading | Act on hints if supported; keep waiting for final response |
| **`200 OK`** | `GET`, `POST`, or `PUT` | Request succeeded; body meaning depends on method/API | Read representation/metadata per contract |
| **`201 Created`** | `POST`, `PUT` | One or more resources created | Check `Location` if present; do not treat as redirect |
| **`202 Accepted`** | Job-creating `POST` | Accepted only; completion unconfirmed | Track job/status monitor per API |
| **`204 No Content`** | `DELETE`, `PUT` | Succeeded with no response content | Do not call JSON parser on empty body |
| **`206 Partial Content`** | `GET` with `Range` | Returned one or more slices of representation | Verify `Content-Range` and validator before assembling |
| **`301`/`302`** | `GET`; possibly `POST` | Permanent/temporary redirect; `POST` may become `GET` | Follow `Location` per method and security policy |
| **`303 See Other`** | Form `POST` | View result resource via retrieval request | Usually `GET` to `Location` |
| **`307`/`308`** | `POST`/`PUT` | Method-preserving redirect; temp/permanent | Replay method/body only if safe and replayable |
| **`304 Not Modified`** | Conditional `GET`/`HEAD` | Stored copy remains reusable | Use cached body, update metadata |
| **`400 Bad Request`** | Any | Syntax/structural error or general client issue | Fix request per error details |
| **`401 Unauthorized`** | Request needing HTTP auth | Lacks valid credentials | Read `WWW-Authenticate`, re-authenticate with bounds |
| **`403 Forbidden`** | Policy-rejected request | Action disallowed | Do not blindly retry; review permissions/policy |
| **`404 Not Found`** | `GET` by ID | Not found or concealed | Check URL, permissions, and resource state |
| **`405 Method Not Allowed`** | `PATCH` on `GET`-only resource | Method unsupported by resource | Read `Allow`; do not auto-switch to another method |
| **`408 Request Timeout`** | Incomplete timely transmission | Server stopped waiting to finish receiving request | Check connection/body; retry only if safe |
| **`409 Conflict`** | State-conflicting `PUT`/`POST` | Operation conflicts with current state | Resolve conflict per API |
| **`410 Gone`** | `GET` retired resource | Unavailable, likely permanently | Stop using old URL, find replacement if any |
| **`412 Precondition Failed`** | `PUT` with stale `If-Match` | Sent HTTP precondition failed | Reload, compare/merge, avoid overwriting |
| **`413 Content Too Large`** | Upload | Request content exceeds limit | Shrink size / pick supported upload method |
| **`414 URI Too Long`** | Long-query `GET` | URI exceeds limit | Shorten URL or redesign request |
| **`415 Unsupported Media Type`** | `POST` body wrong format | Request media type/content coding unsupported | Fix `Content-Type`, `Content-Encoding`, and body |
| **`416 Range Not Satisfiable`** | `GET` with `Range` | Range set unsatisfiable or rejected | Read `Content-Range`, verify offsets and version |
| **`422 Unprocessable Content`** | Valid-JSON `POST` | Instructions in content unprocessable | Fix business data per error details |
| **`428 Precondition Required`** | `PUT` missing `If-Match` | Server requires conditional request | Fetch validator and send precondition |
| **`429 Too Many Requests`** | Rapid burst of requests | Rate/quota limit exceeded | Wait per `Retry-After` if present; backoff, slow down |
| **`500 Internal Server Error`** | Any | Server hit unexpected condition | Log/check outcome; retry very cautiously |
| **`501 Not Implemented`** | Unsupported method/feature | Server lacks required capability | Do not retry unchanged indefinitely |
| **`502 Bad Gateway`** | Via gateway | Upstream returned invalid response | Bounded retry if method permits; inspect gateway |
| **`503 Service Unavailable`** | Any | Service temporarily unavailable | Check `Retry-After`, shed load, backoff |
| **`504 Gateway Timeout`** | Via gateway | Upstream response did not arrive on time | Check outcome; conditional retry, especially for `POST` |

You do not need to memorize every row simultaneously. **Group them by next action**: parse success, track async, redirect, use cache, fix request, authenticate, handle preconditions, throttle rate, or handle server errors.

## 4. Class `1xx`: Interim Info, Not Final Outcome

Status **`1xx Informational`** tells you the request/connection is at an intermediate step.

### `100 Continue`

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 10485760

```

The server can return:

```http
HTTP/1.1 100 Continue

```

The client then proceeds to send the body and wait for a **final response** such as `201`, `413`, or `500`. `100` **does not confirm the upload succeeded**. If the server sends a final response upfront, the client can skip sending the whole body.

### `101 Switching Protocols` and `103 Early Hints`

`101` in HTTP/1.1 protocol upgrades switches the connection to the agreed protocol. `103 Early Hints` delivers advance info like `Link` so clients can prepare resources, while the final response may still be `200`, `404`, or another code.

**Client rule:** Never treat `1xx` as a final business result; high-level HTTP libraries typically handle them below the application interface.

## 5. Class `2xx`: "Success" Still Requires Checking Completion Level and Body

Distinguish **completed**, **created**, **accepted only**, and **partial content**.

### `200 OK`: Read Result per Method and Media Type

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"
Cache-Control: private, max-age=60

{"id":42,"name":"Fountain pen"}
```

The client can parse JSON **if the response actually carries valid JSON content**, and store metadata per caching rules. For `HEAD`, a `200` response **has no body** despite headers matching `GET`. For `POST`, a `200` body may represent an operation result rather than the target resource itself.

### `201 Created`: Confirms Resource Creation

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":1}
```

```http
HTTP/1.1 201 Created
Location: /api/orders/481
Content-Type: application/json

{"id":481,"state":"created"}
```

`Location` in `201` identifies the primary newly created resource when supplied; it is **not a redirect command** like `303`. Clients can save the ID/URI and update app state. Do not blindly call `fetch(response.headers.get('Location'))` unless the contract calls for extra fetching.

### `202 Accepted`: Task May Not Be Done Yet

```http
POST /api/exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"reportId":42,"format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /api/jobs/job-481
Content-Type: application/json
Retry-After: 3

{"jobId":"job-481","state":"queued"}
```

`202` **does not guarantee the job will succeed**, and HTTP defines no mandatory tracking protocol. Using `Location` for a status monitor and `Retry-After` to guide polling are **illustrative API contract choices**. Clients must consult endpoint docs rather than assuming every `202` includes `Location`, JSON, or `Retry-After`.

The client can poll:

```http
GET /api/jobs/job-481 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-481","state":"running"}
```

Later `state` may transition to `succeeded`, `failed`, or `cancelled` depending on the API. **HTTP `200` on the status monitor does not mean the job succeeded**; business state lives in the body.

### `204 No Content` and `205 Reset Content`

`204` confirms the operation succeeded **with no response body**:

```http
HTTP/1.1 204 No Content
ETag: "document-v8"

```

Clients must never call `response.json()` unconditionally on `204`. `205 Reset Content` also carries no content, yet additionally suggests the user agent **reset the document view/input form** that submitted the request, where appropriate. It is not merely an alias for `204`.

### `206 Partial Content`

`206` delivers one or more byte ranges for **`GET`** when the server honors a `Range` request:

```http
GET /files/manual.pdf HTTP/1.1
Host: static.example.test
Range: bytes=0-99

```

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-99/1000
Content-Type: application/pdf
Content-Length: 100

[first 100 bytes of file — illustrative notation only]
```

Clients downloading parts of a file must verify **`Content-Range`, strong ETag/`If-Range`, content coding, and total length**. Never consider a file complete just because `response.ok` is `true` on `206`.

## 6. Class `3xx`: Redirects, `304`, and Next Steps

### Distinguishing Redirects by Method and Permanence

| Code | New URI Permanent/Temporary? | When Auto-Following from `POST`, How Are Method/Body Handled? |
|---|---|---|
| **`301 Moved Permanently`** | Permanent | User agent **may** change `POST` to `GET` |
| **`302 Found`** | Temporary | User agent **may** change `POST` to `GET` |
| **`303 See Other`** | Another resource to view result | Normally creates a **`GET`** request; on `HEAD`, stays `HEAD` |
| **`307 Temporary Redirect`** | Temporary | When auto-following, **keep method**; replay body appropriately |
| **`308 Permanent Redirect`** | Permanent | When auto-following, **keep method**; replay body appropriately |

Example using **Post/Redirect/Get**:

```http
POST /checkout HTTP/1.1
Host: shop.example.test
Content-Type: application/x-www-form-urlencoded

sku=book-42&quantity=1
```

```http
HTTP/1.1 303 See Other
Location: /orders/481/confirmation
Content-Length: 0

```

The client can issue `GET /orders/481/confirmation` to view the result; refreshing the confirmation page will normally not resubmit `POST`. However, **PRG does not by itself prevent all duplicates** if users submit twice or responses drop.

### Why Not Automatically Follow Every `Location`?

`Location` must be resolved (relative or absolute URI), validated for origin/scheme, and guarded against loops. If `307`/`308` steers a `POST` carrying a sensitive body to an untrusted host, replaying the body leaks data. Clients are not forced to follow redirects, and streamed bodies may **not be replayable**.

**Do not treat `201`'s `Location` as a redirect**, and do not treat `301`/`302` as promises to preserve `POST`. In browsers, `fetch` usually auto-follows redirects so app code sees only the **final status**.

### `304 Not Modified`: Not a Redirect

If a client holds `ETag: "css-v7"`:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
If-None-Match: "css-v7"

```

The server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "css-v7"
Cache-Control: public, max-age=60

```

`304` **has no response body**. The cache reuses the **stored body** and updates metadata per HTTP caching. If the client lacks a matching body copy, `304` alone is **not enough** to display the resource. In browsers, Fetch may serve an effective cached response without exposing `304` directly to application code.

## 7. Class `4xx`: Classify Before Deciding What to Fix

A `4xx` response signals an issue tied to the request, capability, or policy per the code's semantics; **it does not mean the client can always fix it alone**. Never lump everything into `"bad request"`.

### Syntax, Size, URI, Media Type, and Content Errors

| Code | Error Class | Example | Action |
|---|---|---|---|
| **`400`** | Request structure/syntax | JSON `{"x":1 "y":2}` | Fix serialization or request syntax |
| **`413`** | Request content too large | 25 MiB upload, 10 MiB limit | Shrink size, use contract-supported upload mechanism |
| **`414`** | URI too long | Huge `GET /search?q=...` | Shorten query or use another endpoint |
| **`415`** | Request body media type/coding unsupported | Sending `text/plain` to JSON-only API | Fix both `Content-Type` and actual body |
| **`422`** | Content parsed yet instructions unprocessable | `{"quantity":-3}` | Fix values or business rules |

For `415`, **`Content-Type` describes the outbound request body**; for `406 Not Acceptable`, **`Accept` describes the desired response**. For `422`, APIs may return field-level validation details, though HTTP does not force every field error to use `422` over `400`.

### Authentication and Authorization: `401` / `403` / `404`

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

A `401` server response must include at least one matching **`WWW-Authenticate` challenge**. Clients can re-authenticate or refresh credentials per workflow; **never retry indefinitely with the same broken token**.

`403 Forbidden` typically states the server understood the request yet refuses due to permissions/policy. `404 Not Found` may be used to **conceal the existence** of forbidden resources. Hence:

- `401`: check authentication; challenges are key signals.
- `403`: check permissions, scopes, tenants, ownership, and policies; refreshing a token does not grant missing permissions.
- `404`: check URI, existence, **or hiding policy**; never assert the resource never existed.

### Resource, Method, and State: `404` / `405` / `409` / `410`

```http
PATCH /api/articles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"title":"New version"}
```

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT
Content-Length: 0

```

**`405` requires `Allow`** from the origin server listing methods currently supported by the target resource. `Allow` **grants no permissions** to the caller. `409 Conflict` points to resource state conflicts per contract; `410 Gone` states the resource is unavailable and the condition is **likely permanent**.

### When Not to Retry Raw `4xx` Requests

In most cases, repeating the exact rejected body/URL/headers produces the exact same error: `400`, `401` with broken token, `403`, `404`, `405`, `409`, `412`, `413`, `415`, `422`, and `428` all normally require **changing inputs or context first**. `408`/`429` have special retry rules, yet never justify infinite retries.

## 8. HTTP Preconditions: `304`, `412`, and `428` Cannot Be Handled Identically

A client updating a document must protect against **lost updates** (overwriting another user's edits). Suppose it reads:

```http
HTTP/1.1 200 OK
ETag: "document-42-v5"
Content-Type: application/json

{"id":42,"title":"Version v5"}
```

And then sends:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
If-Match: "document-42-v5"
Content-Type: application/json

{"id":42,"title":"User A's edit"}
```

### Three Distinct Outcomes

1. Server **requires `If-Match` yet the request omitted it**: may return **`428 Precondition Required`** per API policy.
2. Request **includes `If-Match` yet current ETag mismatches**: may return **`412 Precondition Failed`**.
3. Request **includes `If-Match` and the precondition still holds**: may execute the update, returning **`200`** or **`204`** per contract.

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as API Server
    participant B as Client B
    A->>S: GET /documents/42
    S-->>A: 200 + ETag "v5"
    B->>S: PUT + If-Match "v5"
    S-->>B: 204 (version becomes "v6")
    A->>S: PUT + If-Match "v5"
    S-->>A: 412 Precondition Failed
    Note over A,S: A reloads and resolves conflict
```

**`If-Match` uses strong comparison**; specific strong ETags distinguish versions. `If-Match: *` checks only that a current representation exists and **is insufficient to prevent lost updates** across revisions of an existing resource. Servers must evaluate preconditions and update atomically relative to storage.

### `If-None-Match` and `304`

- Conditional `GET`/`HEAD` with a matching `If-None-Match` can receive **`304 Not Modified`** and reuse the stored copy.
- `PUT` with `If-None-Match: *` when the resource exists typically receives **`412 Precondition Failed`**.
- `If-Range` mismatching during `Range` typically causes the server to **ignore the range and return full `200`**, rather than emitting `412`.

**`428` is not universal across APIs**; RFC 6585 lets origin servers require conditional requests. Contracts must state accepted preconditions and how validators are obtained. **`428` responses must not be stored by caches**.

## 9. Byte Ranges: `206` and `416` Must Be Managed per Representation

Suppose a file is **1,000 bytes**, indices 0 through 999:

```http
GET /files/video.bin HTTP/1.1
Host: static.example.test
Range: bytes=500-999

```

If the server fulfills a single range, the response can be:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 500-999/1000
Content-Type: application/octet-stream
Content-Length: 500

[500 bytes of content — illustrative notation]
```

Clients assembling slices must check `Content-Range` and validators to avoid mixing different versions. If the request is `Range: bytes=1000-` and no range is satisfiable, the server can return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

**`Content-Range: bytes */1000`** reports the total representation length as 1,000 bytes, **not that 1,000 body bytes were sent**. Unreasonable multi-range sets can also be rejected. Never treat `416` as self-proving that the client downloaded a complete file; verify strong ETag/`If-Range`, content coding, total length, and offsets.

## 10. Retries and Timeouts: Method + Known Outcome + Idempotency

Before retrying, separate **receiving an error response** from **not knowing how far the request progressed**.

### HTTP Response vs. Connection Failure

| Observation | What Does the Client Actually Know? | Action |
|---|---|---|
| `408` response | Server emitted status because request did not arrive completely in time | Check link, body replayability, retry policy |
| `429` response | Request exceeded rate-limit policy | Wait per `Retry-After` if present, slow down |
| `500` response | Server reported processing failure | Do not assume writes didn't execute |
| `502` response | Gateway reported invalid upstream response | Safe bounded retry after backoff if permitted |
| `503` response | Service temporarily unavailable | Check `Retry-After`; avoid adding load |
| `504` response | Gateway timed out waiting on upstream | Upstream may still be running; verify outcome before resending writes |
| `TimeoutError`, TLS failure, reset before headers | **No HTTP status observed by client** | Debug connection; write outcome may be unknown |

`408` is **server did not receive full request message**, whereas `504` is **gateway did not receive timely upstream response**. Never turn library timeouts into fake `408` or `504` codes.

### Does No Response Mean the Operation Never Ran?

**No.** Example:

```text
Client POST /orders --> Gateway --> Order Service
                                   |
                                   +--> Order saved successfully
                                   |
                       Gateway timed out before receiving response
Client sees 504 or only a network timeout
```

Clients **cannot determine business state from a timeout alone**. For side-effecting `POST`/`PATCH`, use contract-supported **idempotency keys**, transaction ID lookups, or outcome checks before retrying.

### Idempotency Keys Are an API Contract, Not HTTP "Magic"

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-submit-481

{"productId":42,"quantity":1}
```

This header is an **application-chosen example mechanism**. The server must specify which requests bind to a key, user/tenant scoping, TTL, and duplicate replay responses. Adding the header without backend support **does not stop duplicates**.

### Retry Guidance Table

| Response | Standard `GET` | Data-Creating `POST` |
|---|---|---|
| `401` | Re-authenticate per challenge, bounded attempts | Must get new credentials; avoid replaying when outcome unclear |
| `403` | Do not retry just by waiting longer | Requires permission/policy change |
| `404` | Do not blindly retry; may wait if API specifies eventual creation | Do not retry by default |
| `409`/`412`/`422` | Read error guidance or change preconditions | Resolve conflict/fix data first |
| `429` | Backoff, honor `Retry-After`, respect quota | Retry only if contract ensures safety and quota permits |
| `500` | Consider backoff if transient | Do not retry by default; may already have written |
| `501` | Usually stop or switch to supported feature | Usually stop |
| `502`/`503`/`504` | Bounded retries, backoff | Only when idempotency/outcome is managed |

These rules **do not authorize infinite `GET` retries**: multi-tier retries amplify overload. Enforce total deadlines, retry budgets, concurrency caps, and jitter.

## 11. `Retry-After` and Waiting After `429`/`503`

`Retry-After` takes two valid forms:

```http
Retry-After: 45
```

Value is **45 seconds**, not milliseconds.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:02:00 GMT
```

The second form gives an HTTP-date timestamp: here **09:02 GMT**, roughly 2 minutes from the stated `Date`. Clients must account for clock skew, transit time, and may add backoff to prevent synchronized spikes.

**Neither `429` nor `503` always requires `Retry-After`.** When missing, fall back to the app's retry policy; never assume "retry immediately." If an unusually huge value exceeds the application's total deadline, report inability to retry rather than hanging forever.

### Exponential Backoff and Jitter

```text
attempt=0: baseDelay = 1 second
attempt=1: baseDelay = 2 seconds
attempt=2: baseDelay = 4 seconds
attempt=3: baseDelay = 8 seconds

Cap max delay e.g. at 30 seconds.
Add jitter to prevent thousands of clients retrying together.
If server specifies Retry-After, never use jitter to retry sooner than that duration.
```

This is an **illustrative policy**, not an RFC-mandated algorithm. With multiple workers sharing a token or quota, prefer a **shared queue/rate limiter** over independent per-request retries.

## 12. API Contracts Govern Behavior Beyond HTTP Semantics

HTTP specifies general protocol rules, yet many critical questions are answered only by **endpoint docs**:

| Question | What Can HTTP Tell You? | What Must the API Contract Add? |
|---|---|---|
| `POST /exports` returns `202` | Request accepted, completion unconfirmed | Job ID, status URL, `queued/running/succeeded/failed` states, polling/webhook details |
| `POST /orders` returns `201` | Resource created | Body/schema, result URI, order lookup, duplicate-request policy |
| `PUT /documents/42` returns `428` | Required precondition missing | Whether `If-Match` or another precondition is needed; how to fetch ETag |
| `PUT` returns `412` | HTTP precondition failed | Reload/merge/conflict resolution UI flow |
| `POST` returns `422` | Content understood yet unprocessable | Error codes, field names, business rules |
| `GET` returns `429` | Rate limit exceeded | Limits per token/IP/user, retry budget, quota reset rules |
| `GET` returns `404` | Not found or concealed | Eventual consistency, TTL, future creation possibilities |
| `GET` returns `206` | Partial representation delivered | Resume rules, strong validators, content coding |
| `503` includes `Retry-After` | Wait guidance | Alternate/fallback endpoints, SLA, max retries |

**Never invent contracts from status names:** `202` does not automatically imply a `/status` endpoint; `401` does not automatically imply refresh tokens; `422` does not automatically imply an `errors` array; `201` does not require a JSON body. When an API lacks enough info to act safely, clients should **stop or surface an unknown state** rather than guessing.

### Example: Separating HTTP Status from Business Status

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-481","state":"failed","reason":"Source file unavailable"}
```

`200 OK` means the request to **read job status** succeeded, **not that the job itself succeeded**. Clients must inspect `state` per contract and handle `failed` differently from `succeeded`.

## 13. Response Bodies: When to Parse and When Not To

Not every successful response carries a body; nor does every error response carry JSON.

### Cases Where No Response Body Should Be Assumed

- **`HEAD`:** No response content body, even if final status is `200`, `404`, or `500`.
- **`1xx`:** Informational responses carry no content body under HTTP framing.
- **`204 No Content`** and **`205 Reset Content`:** No response content.
- **`304 Not Modified`:** No response content; reuse cached body instead.
- Some `4xx`/`5xx` responses may return an **empty body** per contract.

With `206`, the body is usually only **part of a representation**; do not parse it as a complete file until assembled properly.

### `Content-Type` and Parsing

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/html; charset=utf-8

<!doctype html><html><body>Maintenance</body></html>
```

If an HTTP client blindly invokes a JSON parser on every error response, it triggers a **secondary parse error** that masks the original `503`. Check `Content-Type` and non-empty body before parsing contract-supported formats.

### Problem Details for APIs

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Quantity must be greater than 0.",
  "errors": [{"field":"quantity","code":"MUST_BE_POSITIVE"}]
}
```

RFC 9457 defines **`application/problem+json`** with common members `type`, `title`, `status`, `detail`, and `instance`. `errors` here is an **API-defined extension**, optional. Never expose stack traces, tokens, SQL, or sensitive data in error responses.

## 14. Caching and Conditional Requests Change What Clients Observe

Caches can spare network requests, emit conditional requests, or serve older representations per policy. When debugging, distinguish:

1. **Fresh cache hit:** Serves stored body, **zero new HTTP requests to origin**.
2. **Revalidation:** Sends `If-None-Match` or `If-Modified-Since`, may receive `304`, and reuses stored body.
3. **Cache miss / representation changed:** Receives `200` with new body.
4. **Proxy/CDN response:** Status observed by the app may differ from what the origin returned to the cache.

### Key Rules to Note

| Header/Status | Behavior to Watch |
|---|---|
| `ETag` | Representation validator; usable in `If-None-Match` or `If-Match` |
| `Last-Modified` | Timestamp validator when appropriate |
| `Vary: Accept-Encoding` | Cache must key representation variants by the relevant request header |
| `Cache-Control: max-age=60` | Response freshness lifetime per freshness rules |
| `Cache-Control: no-cache` | May store, yet must revalidate before reuse per rules |
| `Cache-Control: no-store` | Must not store request/response per applicable rules |
| `Cache-Control: private` | Private caches only under applicable rules; not `no-store` |
| `301` / `308` | Cacheable heuristically when conditions allow; exercise care with permanent redirects |
| `404` / `405` / `410` / `501` | Among statuses cacheable heuristically under suitable conditions |
| `428` / `429` | RFC 6585 prohibits storing responses for these codes in caches |

**Do not conclude every `4xx`/`5xx` is uncacheable**, nor assume a "permanent" status stays cached forever. Method, directives, freshness, auth, and cache type jointly dictate storage and reuse.

### Security When Caching User-Specific Responses

Responses containing personal data may depend on sessions, `Authorization`, tenants, or cookies. Shared caches face strict restrictions for requests carrying `Authorization`; `Vary` does not replace authorization checks. For sensitive APIs, choosing `Cache-Control: private` or `no-store` must align with the data and security model.

## 15. Redirects and CORS: Client HTTP Behaviors Occurring Before App Code

### Automatic Redirects

Browsers and many HTTP libraries auto-follow `301`/`302`/`303`/`307`/`308`. Apps see only the **final** status; `Response.redirected` can report that a redirect happened, though by then the target request has already been sent.

Never treat `Response.redirected` as a sensitive-data guard. When redirects must be blocked, browser `fetch` supports `redirect: 'error'`; server-side HTTP clients can disable auto-follow, read `Location`, and **validate the target URI** before sending the next request.

### CORS Is Not a Distinct HTTP Status

For cross-origin browser calls:

- Preflight `OPTIONS` can fail before the main request is ever sent.
- `401`, `403`, `429`, and `503` responses may genuinely arrive on the wire while JavaScript **is blocked from reading them** due to missing CORS headers.
- Clients may see `fetch()` reject instead of receiving a `Response` to read `status`.

**CORS does not grant authentication or authorization.** `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` govern browser policy; they do not replace `Allow` on `405` and grant no data modification rights.

When scripts need a header not exposed by default, the server can add `Access-Control-Expose-Headers`, such as for `ETag` or `Retry-After`. Adding CORS headers must go hand in hand with secure origin/credential policies.

## 16. JavaScript Fetch: Response Classifier by Method and Contract

In Fetch API, **HTTP `4xx`/`5xx` does not reject the Promise automatically**; inspect `response.status` or `response.ok`. Promises reject on network failures, CORS blocks, or aborts. The snippet below demonstrates a **classification** helper; it does not auto-retry so it never creates unintended side effects.

```js
async function parseBodyWhenApplicable(response, requestMethod) {
  const status = response.status;

  // Cases with no content body.
  if (requestMethod.toUpperCase() === 'HEAD' ||
      (status >= 100 && status < 200) ||
      status === 204 || status === 205 || status === 304) {
    return null;
  }

  const type = response.headers.get('Content-Type') || '';
  const raw = await response.text();
  if (!raw) return null;

  if (type.includes('application/json') || type.includes('+json')) {
    try {
      return JSON.parse(raw);
    } catch {
      return { parsingError: true };
    }
  }
  return raw;
}

async function requestWithExplicitOutcome(url, init = {}) {
  const method = (init.method || 'GET').toUpperCase();
  let response;
  try {
    response = await fetch(url, {
      ...init,
      redirect: init.redirect || 'follow'
    });
  } catch (error) {
    return {
      kind: 'transport_or_policy_error',
      method,
      httpStatusKnown: false,
      reason: String(error)
    };
  }

  const status = response.status;
  const headers = {
    location: response.headers.get('Location'),
    etag: response.headers.get('ETag'),
    retryAfter: response.headers.get('Retry-After'),
    challenge: response.headers.get('WWW-Authenticate'),
    allow: response.headers.get('Allow'),
    contentRange: response.headers.get('Content-Range')
  };

  const body = await parseBodyWhenApplicable(response, method);

  if (status === 202) return { kind: 'accepted_pending', status, headers, body };
  if (status === 204) return { kind: 'completed_no_body', status, headers };
  if (status === 206) return { kind: 'partial_content', status, headers, body };
  if (status === 304) return { kind: 'use_cached_representation', status, headers };
  if (status >= 200 && status < 300) {
    return { kind: 'completed', status, headers, body };
  }
  if (status === 401) return { kind: 'authentication_required', status, headers, body };
  if (status === 403) return { kind: 'access_denied', status, headers, body };
  if (status === 404) return { kind: 'not_found_or_hidden', status, body };
  if (status === 409 || status === 412 || status === 428) {
    return { kind: 'review_state_or_precondition', status, body };
  }
  if (status === 422) return { kind: 'validation_error', status, body };
  if (status === 429) return { kind: 'rate_limited', status, headers, body };
  if (status >= 500) return { kind: 'server_or_gateway_error', status, headers, body };
  return { kind: 'other_http_result', status, headers, body };
}
```

**Intentional limitations of this example:**

- Browsers may **auto-follow redirects**, hiding `301`/`307`.
- Browsers may **handle `304` internally via HTTP cache**; code does not always see `304` directly.
- For `206`, `response.text()` only illustrates branching and **is unsuitable for saving binary bytes**; file downloaders must use `arrayBuffer()`/streams and validate ranges.
- `WWW-Authenticate` or `Retry-After` on cross-origin responses may be unreadable unless exposed via CORS.
- Do not parse every success payload as JSON if the contract allows `application/pdf`, `text/html`, or empty bodies.
- No retries happen inside this helper; callers must decide based on **method, status, and contract**.

### Example Reading Outcomes Properly

```js
const result = await requestWithExplicitOutcome('/api/orders/481');

switch (result.kind) {
  case 'completed':
    console.log('Received successful response:', result.body);
    break;
  case 'accepted_pending':
    console.log('Completion not yet confirmed:', result.body);
    break;
  case 'authentication_required':
    console.log('Appropriate auth flow required');
    break;
  case 'rate_limited':
    console.log('Slow down send rate, check Retry-After');
    break;
  case 'transport_or_policy_error':
    console.log('No readable HTTP status available');
    break;
  default:
    console.log('Handle per API contract:', result.kind);
}
```

Note: `result.kind === 'completed'` means **this HTTP request** succeeded per classification; for status-monitor APIs, the client still needs to check `body.state` to learn whether the **asynchronous job** finished.

## 17. A `GET` Retry Policy and Its Boundaries

Strictly for **safe `GET`** endpoints permitted to retry, you can use this illustrative policy:

```js
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function retryAfterMilliseconds(value, serverDate) {
  if (!value) return null;
  const text = value.trim();
  if (/^\d+$/.test(text)) {
    const seconds = Number(text);
    return Number.isFinite(seconds) ? seconds * 1000 : null;
  }
  const target = Date.parse(text);
  const baseline = serverDate ? Date.parse(serverDate) : Date.now();
  if (!Number.isFinite(target) || !Number.isFinite(baseline)) {
    return null;
  }
  return Math.max(0, target - baseline);
}

async function getWithBoundedRetry(url, maxAttempts = 4) {
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const response = await fetch(url, { method: 'GET' });
    if (response.ok) return response;

    const retryable = [408, 429, 502, 503, 504].includes(response.status);
    if (!retryable || attempt === maxAttempts - 1) {
      throw new Error('HTTP ' + response.status);
    }

    const instructedDelay = [429, 503].includes(response.status)
      ? retryAfterMilliseconds(
          response.headers.get('Retry-After'),
          response.headers.get('Date'))
      : null;

    const base = Math.min(30000, 1000 * (2 ** attempt));
    const jitter = Math.floor(Math.random() * base);
    const delay = instructedDelay === null
      ? jitter
      : Math.max(instructedDelay, jitter);

    if (delay > 120000) {
      throw new Error('Retry duration exceeds application deadline');
    }
    await sleep(delay);
  }
}
```

This is a **pedagogical sample** lacking a total deadline, network-exception handling inside the retry loop, `AbortController`, concurrency controls, `Age`/clock-skew adjustments for date-form `Retry-After`, and a shared queue. Production clients must add those controls. **Never mechanically copy this algorithm onto `POST`/`PATCH`.**

## 18. Java `HttpClient`: Reading Status and Decisive Headers

In Java 11+, `java.net.http.HttpClient` lets apps inspect statuses and response headers while distinguishing HTTP responses from client-side timeouts.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class HttpDecisionExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/documents/42"))
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .GET()
            .build();

        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
            int status = response.statusCode();

            if (status == 200) {
                System.out.println("GET succeeded; inspect Content-Type");
            } else if (status == 304) {
                System.out.println("Reuse cached body if available");
            } else if (status == 401) {
                String challenge = response.headers()
                    .firstValue("WWW-Authenticate").orElse("");
                System.out.println("Authentication required: " + challenge);
            } else if (status == 405) {
                String allow = response.headers()
                    .firstValue("Allow").orElse("");
                System.out.println("Method unsupported; Allow=" + allow);
            } else if (status == 429 || status == 503) {
                String retryAfter = response.headers()
                    .firstValue("Retry-After").orElse("(none)");
                System.out.println("Throttle/wait: " + retryAfter);
            } else if (status >= 300 && status < 400) {
                String location = response.headers()
                    .firstValue("Location").orElse("");
                System.out.println("3xx; check semantics and Location=" + location);
            } else {
                System.out.println("HTTP status: " + status);
            }
        } catch (HttpTimeoutException ex) {
            System.out.println("Java client timeout, not automatically HTTP 408/504");
        }
    }
}
```

**`Redirect.NEVER`** is chosen to observe `3xx` statuses before the library follows automatically. If production apps follow redirects, they must enforce target URI, method/body, credential, and loop policies. This snippet does not implement a cache itself and merely illustrates `304`; never assume Java `HttpClient` automatically manages a full representation cache.

## 19. Observing and Testing with `curl`, Network Tab, and Logs

All URLs below are illustrative. Only execute write/mutating requests against test environments you are permitted to touch.

```bash
# GET: inspect status, headers, and body.
curl -i https://api.example.test/api/products/42

# Follow redirects; note this produces a chain of multiple HTTP requests.
curl -v -L --max-redirs 5 https://docs.example.test/old-guide

# Test conditional GET once ETag is known.
curl -i -H 'If-None-Match: "product-42-v7"' \
  https://api.example.test/api/products/42

# Test byte range (server may return 206, 200, or 416).
curl -i -H 'Range: bytes=0-99' \
  https://static.example.test/files/manual.pdf

# Check status/authentication challenge.
curl -i https://api.example.test/api/profile/me

# Conditional PUT example; run only on a permitted test environment.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "document-42-v5"' \
  --data '{"title":"Updated revision"}' \
  https://api.example.test/api/documents/42

# Separate HTTP status from connect/total timings.
curl -sS -o /dev/null \
  -w 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://api.example.test/api/products/42
```

**Notes on `curl`:** `curl -I` sends **`HEAD`**, not `GET`; `curl --max-time` imposes a client tool timeout on expiry, **not proof that the server returned `408`**. Several `4xx`/`5xx` statuses still leave `curl` exiting with status 0 if the HTTP exchange finished; keep tool exit codes separate from HTTP statuses.

### Network Tab Checklist

| Area | Questions to Answer |
|---|---|
| **Request URL/Method** | What are the final URL, method, redirect chain, and origin? |
| **Request Headers** | Are `Accept`, `Content-Type`, `Authorization`, `If-Match`, `If-None-Match`, `Range` right? |
| **Request Payload** | Was the body formatted properly, complete in bytes, and replayable? |
| **Response Status** | Is this the final status or an intermediate hop's status? |
| **Response Headers** | Are `Location`, `Retry-After`, `WWW-Authenticate`, `Allow`, `Content-Range`, `ETag` present? |
| **Response Body** | Is content present? Which media type? Business data or Problem Details? |
| **Cache/Transfer Size** | Served from network, memory/disk cache, CDN, or service worker? |
| **Timing/Connection** | Slow at DNS/TLS, body upload, upstream wait, or download? |
| **Initiator** | Is the app polling/retrying excessively? |
| **CORS/Preflight** | Was the main request sent, and is JS permitted to read the response? |

### In Microservice Architectures

A `504` emitted by a gateway may not show up in upstream application logs because the gateway generated it. Conversely, upstream might emit a valid `500` that the gateway forwards verbatim. Record **correlation/request IDs**, normalized method/route, per-hop statuses, and latency milestones; **never log tokens, cookies, or PII**.

## 20. Pitfalls to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "`response.ok === true` means all work is finished." | `202` may still have unfinished work; `206` is only a partial slice. |
| "Every `2xx` has a JSON body." | `204`/`205` have no content; `HEAD` also has no body. |
| "`201 Location` means the browser must redirect." | `201` identifies the newly created resource; distinct from `3xx`. |
| "`302` and `307` preserve methods identically." | `302` permits rewriting `POST` to `GET`; `307` forbids changing method when auto-following. |
| "`304` is another kind of redirect." | `304` revalidates caches, not pointing to a new URL. |
| "`404` proves the resource never existed." | It may simply be not found or deliberately concealed. |
| "`405` means the caller lacks permission." | `405` means method unsupported by the resource; `Allow` is mandatory. |
| "`401` and `403` both just need a token refresh." | `401` concerns credentials; `403` usually concerns permissions/policy. |
| "`406` and `415` are identical." | `406` involves desired response format; `415` involves request payload format. |
| "`409`, `412`, and `428` are all the same conflict." | `409` is state conflict, `412` is sent precondition false, `428` is required precondition missing. |
| "`If-Match: *` prevents every lost update." | Checks existence only, not matching the exact read version. |
| "`416` means the entire file finished downloading." | Verify `Content-Range`, validator, and received bytes. |
| "`429` means retry immediately." | Wait/throttle down, honor `Retry-After` and rate limiters. |
| "`500` means `POST` caused no side effects." | Server may have written data before generating the error response. |
| "`502` and `504` both mean the server is dead." | `502` is invalid upstream response; `504` is gateway timeout. |
| "Client-side timeout is `504`." | No HTTP response may exist at all. |
| "Idempotent means retries get the same response." | Only requires equivalent **intended effect**. |
| "All `5xx` are retryable, no `4xx` is retryable." | Check exact code, method, body, outcome, and API contract. |
| "Every HTTP error status definitely carries Problem Details." | Body may be empty, HTML, text, or JSON per contract. |
| "`Vary` is enough to protect private data." | Authorization and cache/auth rules are separate mechanisms. |
| "CORS allowed means no auth needed." | CORS does not replace authentication/authorization. |

## 21. Comprehensive Practice Scenarios with Answers

**Scenario 1 — Creating an order:** `POST /orders` returns `201` with `Location: /orders/481`. Must the client automatically redirect to `Location`?

**Answer:** No. `201` confirms creation; `Location` identifies the new resource. Whether to `GET` it afterward depends on the contract.

**Scenario 2 — Exporting a report:** `POST /exports` returns `202`, body `{"jobId":"j1","state":"queued"}`. Can the UI immediately show "Report exported successfully"?

**Answer:** No. We only know the request was accepted. Track job state per API and distinguish `succeeded` from `failed`.

**Scenario 3 — Deleting a resource:** `DELETE /items/42` returns `204`. Calling `response.json()` throws an error. Why?

**Answer:** `204` has no body. The client should handle success without parsing JSON.

**Scenario 4 — `POST` redirect:** `POST /checkout` receives `303` pointing to a confirmation page. What should the client do?

**Answer:** Per `303` semantics, normally issue `GET` to the URI in `Location` to view the result; do not replay the order-creating `POST` to the confirmation URI.

**Scenario 5 — API redirect:** `POST /api/uploads` receives `307` to a different host. Should it automatically replay a body containing secret data?

**Answer:** Not before checking URI/origin policies and replayability. `307` preserves method when followed, yet does not force clients to follow every target.

**Scenario 6 — Cache:** `GET` with `If-None-Match: "v5"` gets `304`. Where does the client get the body?

**Answer:** From the **previously stored representation**; `304` sends no new body.

**Scenario 7 — Auth:** `GET /me` receives `401` with `WWW-Authenticate: Bearer`. Appropriate reaction?

**Answer:** Run a valid credential-acquisition/login flow if supported; never retry forever with the same invalid token.

**Scenario 8 — Missing permission:** Valid user receives `403` on `DELETE /reports/42`. Will refreshing the token with the same scopes grant delete rights?

**Answer:** No. Requires valid permission/scope or policy change.

**Scenario 9 — Wrong method:** `PATCH /articles/42` receives `405` with `Allow: GET, HEAD, PUT`. Should the client auto-switch to `PUT`?

**Answer:** No. `PUT` carries full-replacement semantics unlike `PATCH`; understand contract, payload, and permissions before changing methods.

**Scenario 10 — Precondition:** `PUT` sends `If-Match: "v3"` while server is at v4, receiving `412`. Should client blindly swap `If-Match` to v4 and resend the old body?

**Answer:** No. Reload, compare/merge to avoid overwriting someone else's edits.

**Scenario 11 — Missing precondition:** `PUT` omits `If-Match` and the server returns `428`. What should the client do?

**Answer:** Check required condition contract, `GET` to acquire a suitable validator, and send a conditional request to prevent lost updates.

**Scenario 12 — Byte range:** 1,000-byte file, `Range: bytes=1000-` receives `416` with `Content-Range: bytes */1000`. Does that prove the client already has all 1,000 bytes of the same version?

**Answer:** No. It reports current representation length; verify stored bytes and validator.

**Scenario 13 — Rate limit:** Client gets `429` and `Retry-After: 30`. Should it resend after 30 milliseconds?

**Answer:** No. `Retry-After: 30` means **30 seconds**. Still cap attempts and throttle overall rate.

**Scenario 14 — Upstream timeout:** Gateway returns `504` after `POST /payments`. Client has no transaction ID. Can it conclude the payment did not run?

**Answer:** No. Backend may have processed it; use idempotency/outcome reconciliation per contract.

**Scenario 15 — JavaScript timeout:** `fetch` is cancelled by `AbortController` before headers arrive. Can it record HTTP status `408`?

**Answer:** No. Client observed no HTTP status; this is a client-side abort/timeout.

**Scenario 16 — Content negotiation:** `GET` sends `Accept: application/xml` yet the API only has JSON and declines a default. Which code fits?

**Answer:** `406 Not Acceptable`. Do not confuse with `415` for request body media type/coding.

**Scenario 17 — Job monitor:** `GET /jobs/j1` returns `200` with `{"state":"failed"}`. Should the job be treated as succeeded because HTTP was `200`?

**Answer:** No. The HTTP status read request succeeded; the business job failed.

**Scenario 18 — Cached error:** `GET /docs/old` once received `410` and was cached, yet the server now restored content. Why might a client still see the error?

**Answer:** `410` can be cached heuristically when conditions allow; inspect freshness, invalidation, and cache policies.

## 22. Final Checklist: Deciding by Status, Method, and Contract

Before shipping response-handling code, verify:

1. **Is there a readable HTTP response?** Do not label network failures `500` or `504` when status is absent.
2. **What is the method?** Identify safe, idempotent, and side-effect traits of that request.
3. **Which category does the status code belong to?** Completed, accepted only, redirect, cache, client error, or server/gateway error?
4. **Does a body exist?** Especially for `HEAD`, `1xx`, `204`, `205`, `304`.
5. **Which headers drive next steps?** `Location`, `WWW-Authenticate`, `Allow`, `Content-Range`, `ETag`, `Retry-After`.
6. **What does the API contract specify?** Media types, error schemas, job monitors, idempotency, versioning, quotas, ownership, and retries.
7. **If redirecting, is the target URL safe?** Check scheme/origin, loops, method, and body replayability.
8. **If caching, is the right representation selected?** Check `Vary`, freshness, validators, permissions, and cache type.
9. **If failing, could a retry create duplicates?** Only retry with bounded attempts/deadlines/backoff and controlled outcomes.
10. **Should intermediary layers be inspected?** Cross-check browser, CDN, gateway, application, upstream, and logs/traces.
11. **Are there CORS/preflight symptoms?** Never confuse browser response-access blocks with server-emitted status codes.
12. **Is the business outcome confirmed?** `202` and `200` on a job monitor do not themselves guarantee full job success.

**Conclusion:** A dependable HTTP client does more than check "`2xx` or not." It combines **status code + HTTP method + URL/headers/body + API contract + cache/connection state** before deciding whether to parse, redirect, poll a job, re-authenticate, resolve a conflict, throttle down, retry, or stop. That preserves semantic correctness across client–server interactions and guards against duplicate writes, lost updates, data leaks, and retry storms.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, status codes, headers, conditional requests, ranges, and content negotiation.
- [RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1) and [Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): basis for method-aware retries.
- [RFC 9110 — Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): distinguishing `1xx`–`5xx` codes.
- [RFC 9110 — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13), [Range Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-14), [Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12): handling preconditions, byte ranges, and representations.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache freshness, validators, `Vary`, and response reuse.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `428 Precondition Required` and `429 Too Many Requests`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): `invalid_token`, `insufficient_scope`, and HTTP Bearer challenges.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): structured error representations.
