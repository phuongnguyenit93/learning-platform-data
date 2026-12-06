# Syntactically Invalid Requests vs. Valid Requests with Business Rule Errors

Two requests can both result in `4xx` server errors yet fail at **completely different layers**. The first request may be rejected **before the HTTP server can even identify the target object**, because the message lacks `Host`, has invalid request-line syntax, or contains unparseable JSON. The second request may be **completely valid syntactically**, yet ask for an unacceptable operation: buying a negative quantity, ordering beyond available stock, making an invalid order state transition, or updating against a stale data version.

Understanding this distinction tells the client **whether to fix formatting or fix intent**, helps servers return accurate **status codes**, and lets operations teams pinpoint errors at the proxy, parser, schema, authentication, or business layer.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Within the broader HTTP request–response picture—URLs, methods, headers, bodies, status codes, protocol versions, and connections—it focuses on **the boundary between message validity, data readability, and request execution feasibility**, connecting directly to caching, redirects, content negotiation, and transport errors.

After this lesson, you will:

- Distinguish **HTTP syntax errors**, **content syntax errors**, **schema/validation errors**, and **business rule or resource-state errors**.
- Know when to consider `400`, `409`, `412`, `415`, `422`, and related statuses; avoid treating `422` as a catch-all code for every business error.
- Understand the processing order from network/framing to authentication, authorization, validation, and transactions.
- Design usable error responses with stable machine-readable codes without leaking secrets.
- Practice diagnosing with `curl` and mapping errors in Java Spring Boot.

> Hostnames `*.example.test` and IDs in this lesson are illustrative. HTTP examples highlight the parts under discussion; request snippets with a body that omit `Content-Length` are **logical excerpts**, not complete HTTP/1.1 byte streams to send verbatim. In real transmission, clients/libraries must use valid framing.

## 1. A request passes through multiple inspection layers

A server does not jump straight from received bytes to business logic. A request typically passes through several layers:

```mermaid
flowchart TD
    A[Receive connection and protocol bytes] --> B{Valid HTTP framing / syntax?}
    B -- No --> X[400 or protocol error / close connection]
    B -- Yes --> C{Acceptable target URI, method, headers?}
    C -- No --> Y[400, 404, 405, 414, 431 ...]
    C -- Yes --> D{Supported media type and content coding?}
    D -- No --> Z[415 or matching response]
    D -- Yes --> E{Body parseable?}
    E -- No --> F[Commonly 400 Bad Request]
    E -- Yes --> G{Data matches schema/contract?}
    G -- No --> H[400 or 422 per contract]
    G -- Yes --> I{Authentication, authorization, and preconditions?}
    I -- No --> J[401, 403, 412, 428 ...]
    I -- Yes --> K{Business rules and current state?}
    K -- No --> L[409, 422, or matching status]
    K -- Yes --> M[Execute operation and return response]
```

This diagram shows **question groups**, not a mandatory execution order for every server. For example, authentication may run before reading a large body, or a gateway may block immediately based on header size; systems should avoid expensive work before completing necessary checks. Never deduce that a specific status proves the exact failing layer without logs.

| Layer | Check question | Example |
|---|---|---|
| Connection/protocol | Was a complete request received? | TLS handshake failure, timeout, invalid HTTP/2 stream. |
| HTTP message syntax | Are request-line, header fields, and framing valid? | HTTP/1.1 with two `Host` fields, wrong `Content-Length`. |
| Routing / HTTP semantics | Are method and target supported? | `POST` to a route that supports only `GET`. |
| Content representation | Are content coding/media type supported? | API accepts only JSON, but client sends XML. |
| Content parser | Can bytes be decoded/parsed into JSON/form? | JSON missing a closing quote. |
| Schema | Are fields typed, required, and within bounds? | `quantity` must be a positive integer. |
| Security / preconditions | Valid token, permissions, matching resource version? | `If-Match` does not match current ETag. |
| Business / state | Is the operation allowed in actual state? | Insufficient stock or already-shipped order cannot be canceled. |

**Key distinction:** “A valid message” does not mean “an allowed operation,” and “the operation cannot be executed” does not mean “the JSON is syntactically malformed.”

## 2. Syntactically invalid HTTP requests

HTTP/1.1 defines rules for representing the request-line, header section, and message length. A structurally valid example:

```http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

The request-line has three space-separated parts: `method`, `request-target`, and `HTTP-version`. Header lines follow `field-name: field-value`. A blank CRLF line ends the header section. **Structurally invalid bytes may be rejected before any controller is ever invoked.**

### 2.1. Invalid request-line or request-target

Intentionally **invalid** example, shown only to identify the error:

```text
GET products/42 HTTP/1.1
Host: api.example.test
```

For standard origin-form requests, the request-target must start with `/`, so `products/42` is not valid origin-form. A normal request is:

```http
GET /products/42 HTTP/1.1
Host: api.example.test

```

Another error is putting raw spaces into the request-target:

```text
GET /search?q=java http HTTP/1.1
Host: api.example.test
```

Spaces inside query data must be properly encoded, e.g.:

```http
GET /search?q=java%20http HTTP/1.1
Host: api.example.test

```

In browser URLs, fragments like `#section` are handled client-side and **not sent in the HTTP request-target**. When `#` is needed as path or query data, it must be encoded as `%23`.

Beyond syntax errors in the request-target, a request can be rejected for URI length (`414 URI Too Long`), distinct from a long request that the server still accepts.

### 2.2. Missing, duplicate, or invalid `Host`

HTTP/1.1 requires clients to send `Host`. The server must return `400 Bad Request` if a request lacks `Host`, has **multiple `Host` fields**, or has an invalid `Host` value. Example:

```text
GET /v1/orders HTTP/1.1
Host: api.example.test
Host: alternate.example.test
```

This is not a request with “two fallback hosts.” The server must not arbitrarily pick the first or last field to resolve the conflict. `Host` and `:authority` concern the **target**, not user permission authentication.

For requests passing through a forward proxy with an **absolute-form** request-target, the proxy uses the URI authority in the request-target to identify the target and constructs an appropriate `Host` when forwarding. Never intentionally craft messages with conflicting targets across layers.

### 2.3. Header fields have their own syntax

Header field names must follow HTTP token syntax; values must not inject CR/LF to forge extra fields or split messages. Invalid, oversized, or inconsistent headers can trigger rejection.

| Case | Issue | Possible response |
|---|---|---|
| Header name contains invalid characters | Invalid field syntax | `400` or connection closed per protocol. |
| Duplicate `Host` in HTTP/1.1 | Cannot validly determine authority | Mandatory `400` under HTTP/1.1. |
| Header section too large | Exceeds receiver limits | `431 Request Header Fields Too Large`, or equivalent handling. |
| Field value contains invalid CR/LF | Risk of header injection or message-boundary confusion | Reject request; never concatenate blindly. |

Not every field error forces `431`: that status is specifically helpful when the server refuses to process because **header fields are too large**, whereas ordinary syntax errors usually receive `400`.

### 2.4. Framing and content length limits

Example HTTP/1.1 POST sending JSON:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 27

{"sku":"p-42","quantity":2}
```

Here the ASCII body is **27 bytes**; `Content-Length` specifies the **content byte count**, not Unicode character count. HTTP libraries usually calculate length and framing automatically.

Cases to check:

- `Content-Length` is not a valid number or multiple `Content-Length` values conflict.
- `Content-Length` does not match the actual bytes sent.
- HTTP/1.1 receives both `Content-Length` and `Transfer-Encoding` in the same message; this is a dangerous signal requiring strict framing handling rather than guessing.
- Client closes the connection mid-stream or proxy cuts off before all bytes arrive.

Broken framing can cause the server to return `400`, reject the request, or close the connection. **There is no guarantee an HTTP status will always be returned**, since failures can occur while still reading the message. Do not attempt to simulate conflicting framing against live systems; it relates to HTTP request smuggling risks.

## 3. Valid HTTP syntax, yet unreadable content

Suppose the request-line, `Host`, and framing are all valid. The server still needs to **know the content's media type**, decode any content coding, and parse bytes in that format.

### 3.1. Unsupported media type: `415`

An API specifies JSON, yet the client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Content-Length: 17

<order id="123"/>
```

Here the ASCII XML is **17 bytes**; framing is valid, yet the endpoint does not accept this media type. An appropriate response is **`415 Unsupported Media Type`**. `415` can also apply to an unsupported **content coding**, depending on the request/implementation.

**Do not confuse `Accept` with `Content-Type`:** `Content-Type` describes the body **sent by the client**; `Accept` states the media type of the **response the client wants**. A server unable to satisfy `Accept` can return **`406 Not Acceptable`**, not `415`.

### 3.2. Unparseable JSON: usually `400`

Consider the body:

```json
{"sku":"p-42","quantity":}
```

The value after `:` is missing. This is a **JSON syntax error**, not the rule “quantity must be positive.” The parser cannot build a valid JSON object to run business checks.

Another example:

```text
{"sku":"p-42", quantity:2}
```

Property name `quantity` is unquoted, violating JSON rules. Many APIs return `400 Bad Request` for both cases. Some APIs include custom error codes in the response body; clients must follow the contract, yet **you should not assign `422` to broken JSON without distinguishing syntax errors**.

### 3.3. Inconsistent content encoding or charset

If a client declares `Content-Encoding: gzip` but sends bytes that are not valid gzip, the server cannot decode content to pass to the JSON parser. The response depends on policy: a request error, `415` if the content coding is rejected, or a documented status. Do not default to calling this “a business error.”

For modern JSON over HTTP, UTF-8 is standard; client and server must agree on byte encoding. **Byte-decoding errors** differ from **JSON parse errors**, and both differ from valid JSON with invalid field values.

## 4. Syntactically valid JSON can still violate schema

JSON can parse cleanly yet violate the API contract. Suppose `POST /v1/orders` expects:

```json
{
  "sku": "p-42",
  "quantity": 2
}
```

Contract: `sku` is a non-empty string, `quantity` is an integer of at least 1.

| Submitted JSON | Parseable? | Next issue |
|---|---|---|
| `{"sku":"p-42","quantity":2}` | Yes | Valid at the example schema level. |
| `{"sku":"p-42","quantity":"two"}` | Yes | Wrong type: string instead of integer. |
| `{"sku":"p-42","quantity":null}` | Yes | Missing quantity value if field requires non-null. |
| `{"sku":"p-42"}` | Yes | Missing required `quantity` field per contract. |
| `{"sku":"","quantity":2}` | Yes | `sku` must not be empty. |
| `{"sku":"p-42","quantity":-2}` | Yes | `quantity` violates minimum bound. |

These cases **are not JSON syntax errors**. After parsing JSON, the server must still validate shape, data types, bounds, cross-field constraints, and business meaning.

### 4.1. `400` or `422` for schema validation?

**There is no HTTP rule requiring every schema error to use `422`.** Many frameworks use **`400 Bad Request`** when binding/validation fails, especially for type mismatches or missing required fields. Other APIs deliberately use **`422 Unprocessable Content`** when the media type is understood and content syntax is valid, yet the instructions inside the content cannot be processed.

Thus, either choice is reasonable if the contract is consistent:

- **`400`** for general request input errors, including deserialization failures or validation errors per framework defaults.
- **`422`** when the API explicitly distinguishes “media type and content syntax understood, but requested content instructions cannot be carried out.”

A helpful convention is **`400` for JSON parsing/basic binding** and **`422` for structured business-data constraints**, though this is a **design decision**, not a mandatory standard. More important is returning machine-readable error codes, field details, and clear documentation so clients can fix requests.

### 4.2. Unknown fields, wrong types, and null

Do not leave framework behavior implicit:

- Does the API accept unknown fields or reject them to catch typos?
- Does `null` mean “clear value,” “not provided,” or “invalid”?
- Are decimals silently truncated to integers?
- Must date strings include a timezone?
- How are values overflowing `int`/`long` handled?

For example, `{"quantity":"2"}` **is valid JSON**, yet if the server expects an integer, whether a string is coerced into a number is a **binder/API contract rule**—it cannot be deduced from HTTP. Rules must be tested and consistent so one client isn't accepted while another fails unexpectedly.

## 5. Valid schema, yet invalid business logic

This is the core distinction emphasized by the lesson title. Suppose a client sends a valid request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 27

{"sku":"p-42","quantity":2}
```

The body has the right media type, parses cleanly, has the right field types, and a positive quantity. Yet the server may **still be unable to execute it**:

- Product `p-42` has been discontinued.
- Inventory has 1 unit left, yet the client orders 2.
- The customer exceeds policy order limits.
- The promo code has valid syntax yet does not apply to this product.
- The order is in `SHIPPED` state, where cancellation is disallowed by the state machine.
- A resource creation request conflicts with an existing resource.

These are **domain-rule, state, or conflict errors**, not HTTP/JSON syntax errors. **The appropriate status depends on the nature of the failure**: sometimes `409 Conflict`, sometimes `422 Unprocessable Content`, possibly `403 Forbidden` or another code matching the contract.

### 5.1. `422 Unprocessable Content`

`422` describes cases where the server **understands the media type** and **content syntax is valid**, yet **cannot process the instructions contained in the content**. Example:

```json
{
  "sku": "p-42",
  "quantity": -2
}
```

The JSON and structure are readable, yet creating an order with a negative quantity violates API rules. If the API uses `422` for this error, the response should identify which field and rule failed.

Another example is booking with `startAt` after `endAt`: both timestamps parse cleanly, yet the time interval is invalid in the business domain. `422` can fit when the error lies within the **request content** itself.

**Note:** `422` does not mean “every valid request that didn't succeed.” Expired tokens are authentication issues, mismatched `If-Match` is a precondition failure, nonexistent routes concern the target resource, and conflicts with current state often need separate handling.

### 5.2. `409 Conflict` and resource state

`409 Conflict` fits when a request cannot complete due to **a conflict with the current state of the target resource or related system state**. Example:

```text
POST /v1/orders
Body: {"sku":"p-42","quantity":2}

Current inventory state: 1 item remaining
Rule: must deduct inventory atomically before confirming order
```

The API can return `409` because the operation conflicts with current inventory state. The response should indicate safe recovery steps, such as refreshing inventory and letting the user adjust quantity. Another common case is **creating a record with a duplicate unique key** conflicting with an existing record.

**Subtle distinction from `422`:** A rule like “`quantity` must be at least 1” is typically a constraint on **the content itself**; “`quantity=2` while current stock is only 1” depends on **server state at processing time**. An API might still use `422` for insufficient stock under its own contract, yet `409` clearly communicates **conflict with current state**.

### 5.3. Business state machines

Suppose an order has the state flow:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: Pay
    CREATED --> CANCELLED: Cancel
    PAID --> SHIPPED: Hand over for shipping
    PAID --> CANCELLED: Cancel while allowed
    SHIPPED --> DELIVERED: Delivered successfully
    CANCELLED --> [*]
    DELIVERED --> [*]
```

This is a **hypothetical application's** state machine, not a universal rule for all ordering systems. A request `POST /orders/o-149/cancel` can be completely valid in syntax, schema, and permissions, yet **if the order is `DELIVERED`, cancellation is disallowed**. `409` is appropriate when the failure stems from current state conflicting with the transition; the response can return a machine code like `ORDER_NOT_CANCELLABLE`.

### 5.4. Transactions must protect business rules

It is not enough for code to do:

```text
1. SELECT stock = 2
2. If requested quantity <= 2, accept
3. UPDATE stock = stock - quantity
```

If two requests run concurrently, both can read the same stock before updating. You need a **transactional** solution: appropriate locks, optimistic concurrency, conditional SQL updates, or equivalent invariant-preserving mechanisms. Returning `409` is only meaningful when **the operation truly avoids corrupting data**.

HTTP status codes report outcomes at the protocol layer; database and transaction logic guarantee business invariants hold.

## 6. Precondition failures are a separate group: `412` and `428`

When a client edits a resource it read earlier, the server can require the change **only if the current version still matches**. Example:

```http
PATCH /v1/orders/o-149 HTTP/1.1
Host: api.example.test
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"Giao buổi sáng"}
```

This example is a **logical excerpt** omitting body framing. `If-Match` is a standard request header carrying a validator such as a strong ETag.

- If the current ETag is still `"order-v7"` and other checks pass, the server can apply the change.
- If the ETag has moved to `"order-v8"`, the precondition no longer holds; the server typically returns **`412 Precondition Failed`** without applying the requested change.
- If the API requires a precondition to prevent lost updates and the request **omits** the required precondition, the server can return **`428 Precondition Required`**.

Do not change `412` to `422` just because the JSON body is valid and the request could not execute. **HTTP preconditions have their own dedicated status codes**.

### 6.1. `412` vs. `409`

| Scenario | Reasonable status | How client recovers |
|---|---|---|
| `If-Match` does not match current ETag | `412 Precondition Failed` | Re-GET resource/ETag, review changes, and resubmit conditionally. |
| API requires `If-Match` but client omits it | `428 Precondition Required` | Read validator and include precondition per contract. |
| No precondition used, but update conflicts with existing state | `409 Conflict` | Reload state and resolve business conflict. |
| Body requests negative quantity or impossible time range | `422` or `400` per contract | Fix input data; do not blindly retry identically. |

Preconditions do not replace **authorization**. A client holding a valid ETag still needs permission to modify the resource.

## 7. Status code selection table by failure nature

**No table replaces RFC semantics and API contracts**, yet the table below guides choosing accurately instead of dumping everything into `400` or `422`.

| Status | Error category | Appropriate usage example |
|---|---|---|
| **`400 Bad Request`** | Request cannot/should not be processed due to client error such as syntax or framing | Malformed request-line, HTTP/1.1 missing `Host`, unparseable JSON; many APIs also use for schema validation. |
| **`401 Unauthorized`** | Missing valid credentials for protected resource | Expired token; response must carry a `WWW-Authenticate` challenge. |
| **`403 Forbidden`** | Request understood, yet execution refused | Caller is not permitted to perform the operation. |
| **`404 Not Found`** | Target representation/resource not found or existence intentionally hidden | Wrong URL or resource hidden by policy. |
| **`405 Method Not Allowed`** | Method is known, yet unsupported for target resource | `DELETE /health` when endpoint forbids DELETE; response must include `Allow`. |
| **`406 Not Acceptable`** | No response representation satisfies acceptable negotiation constraints | Client accepts only `application/pdf`, endpoint returns only JSON per policy. |
| **`409 Conflict`** | Conflict with current state | Delivered order cannot be canceled, domain version conflict, insufficient stock per contract. |
| **`410 Gone`** | Resource is known to be unavailable permanently or long-term | Endpoint/resource intentionally retired. |
| **`412 Precondition Failed`** | HTTP precondition failed | `If-Match` ETag mismatch. |
| **`413 Content Too Large`** | Request content exceeds server limit | File upload too large. |
| **`414 URI Too Long`** | Request target too long | Stuffing large JSON into query. |
| **`415 Unsupported Media Type`** | Request media type or content coding unsupported | Sending XML to a JSON-only API. |
| **`422 Unprocessable Content`** | Content type understood and syntax valid, yet instructions cannot be processed | Invalid date range, negative quantity under a `422` contract. |
| **`428 Precondition Required`** | Server requires conditional requests | `If-Match` mandatory to modify resource. |
| **`429 Too Many Requests`** | Exceeded rate-limit policy | Client sends too many requests; may include `Retry-After`. |
| **`501 Not Implemented`** | Server does not recognize or support method functionality | Method unsupported by server at protocol level. |

**Two common pitfalls:**

1. `405` vs. `501`: `405` means the server recognizes the method yet **the target resource disallows it**, whereas `501` concerns general server support/recognition of the method. A `405` response must include `Allow` listing currently supported methods for that resource.
2. `404` is not a “business-invalid JSON” code; it concerns the **target resource**. An API can also use `404` to avoid revealing the existence of restricted resources per policy.

`5xx` server errors like `500` or `503` describe different situations: internal failures or temporary unavailability. A timeout or TLS failure may even happen **before any HTTP status exists**. Never label every business failure a “server error” when the request actually violates the contract or conflicts with managed state.

## 8. Distinguishing `400`, `415`, `422`, and `409` on the same endpoint

Suppose an API is:

```text
POST /v1/orders
Content-Type: application/json

Schema: sku is a non-empty string; quantity is an integer >= 1.
Rules: sku must be on sale; ordered quantity cannot exceed current stock.
```

We can classify:

| Request/condition | Where did it fail? | Candidate status |
|---|---|---|
| Body `{"quantity":}` | Unparseable JSON | `400` |
| Body is XML, API accepts only JSON | Unsupported media type | `415` |
| Body `{"sku":"p-42","quantity":"two"}` | Type/schema error | `400` or `422` per contract; usually `400` when binder fails deserialization. |
| Body `{"sku":"p-42","quantity":-2}` | Valid JSON syntax, invalid data rule | `422` or `400` per contract. |
| Body `{"sku":"p-42","quantity":2}`, stock has 1 | Conflict with current inventory state | `409` is often helpful; some APIs use `422` per contract. |
| Valid body, missing token | Authentication | `401` |
| Valid body, valid token, not allowed to buy | Authorization | `403` |
| Valid body, required ETag mismatch | HTTP precondition | `412` |
| Valid request, order created | Success | `201 Created` typically fits when a new resource is created. |

From this table, the exact same valid JSON string can yield `201`, `409`, `412`, or `403` depending on **context**. Debugging requires reading **request + system state + status + response body**, not merely checking the JSON parser.

## 9. Designing usable error responses with Problem Details

Returning only `HTTP/1.1 422` does not tell the client which field failed. The **Problem Details for HTTP APIs** standard (RFC 9457) defines how to express error info using media type **`application/problem+json`**.

Example response when quantity is invalid:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order data violates constraints",
  "status": 422,
  "detail": "quantity must be at least 1",
  "instance": "/v1/requests/req-7",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "positive_required"
    }
  ]
}
```

The response above is a **logical example**: when actually sending over HTTP/1.1, the server must frame the body properly; `Content-Length` is omitted here to focus on structure. Fields:

| Member | Meaning | Things to note |
|---|---|---|
| `type` | URI identifying **the problem type** | Clients can branch on stable types; URI can point to error documentation. |
| `title` | Short summary of the problem type | Usually stable per type, can be localized. |
| `status` | HTTP status code reflecting the situation | **The HTTP response status** is authoritative; body member aids logging/inspection. |
| `detail` | Specific explanation for this occurrence | Helpful for human readers; should not be the sole string clients parse for logic. |
| `instance` | URI reference identifying the specific occurrence | Useful for correlation/support; not necessarily the called endpoint. |
| `errors` | **API-defined extension member** | **Not** a mandatory field-errors structure in RFC 9457. |

**Design principles:**

- Machine codes like `positive_required` or problem `type` should remain stable across translations.
- Never expose stack traces, SQL, internal hosts, tokens, cookies, or personal data in `detail`.
- Use field paths such as JSON Pointers if the API defines clear rules; ensure clients do not confuse `/quantity` with a resource URI.
- Include an independent request/correlation ID to look up internal logs.
- Avoid error bodies that contradict the HTTP status, such as HTTP `200 OK` with `"status":422` in the body when the request actually failed.

**Not every error needs the same body.** Framing errors before parsing, pre-TLS errors, or proxy responses may not carry `application/problem+json`. `WWW-Authenticate` for `401`, `Allow` for `405`, and `Retry-After` in certain scenarios have protocol-specific roles that cannot be replaced by an arbitrary JSON field.

## 10. Layer-by-layer checks and client recoverability

Clients should react based on **root cause**, not automatically retry every `4xx` request.

| Error | Typical appropriate client action | Avoid |
|---|---|---|
| `400` bad JSON/URI | Fix encoding and request construction; display invalid fields if any | Retrying verbatim repeatedly. |
| `415` | Send media type/content coding supported by API | Changing only `Accept` when the issue is request `Content-Type`. |
| `422` validation | Let user correct input, preserving safe input | Guessing/auto-patching business rules. |
| `409` conflict | Reload current state, resolve conflict, then retry per policy | Rapidly retrying without checking data. |
| `412` | Re-GET ETag/representation, compare, and update conditionally | Dropping `If-Match` to force overwrite. |
| `401` | Refresh credentials / re-authenticate per system mechanism | Infinite retries with expired token. |
| `403` | Check permissions/role/resource; report denial | Changing `Origin` or `Host` to bypass checks. |
| `429` | Reduce rate, honor `Retry-After` when provided | Firing more requests immediately. |
| `503` | Retry with reasonable backoff if safe to retry | Blindly resending data-creating `POST` without duplicate protection. |

**Idempotency and retries:** `GET`, `PUT`, and `DELETE` have idempotent semantics under HTTP; `POST` and `PATCH` do not by default. Even when a network error occurs, the server may **have already processed the request** before the client saw a response. To prevent duplicate creations on `POST`, APIs can support an application-layer idempotency key with explicit scope and expiration. Never infer that `5xx` or a timeout guarantees the operation did not execute.

## 11. Security: never let validation and parsers disagree

Discrepancies between parsing layers are a root cause of many security vulnerabilities. Notable cases:

- **HTTP request smuggling:** proxy and backend disagree on framing or handle conflicting headers differently. Mitigation: standard-compliant parsers, rejecting ambiguous messages, and avoiding ad-hoc string-based HTTP parsing.
- **Header injection:** inserting CR/LF from user input into headers or responses. Mitigation: use header-building APIs that validate field values.
- **Path traversal:** router, proxy, and application decode `%2F`, `..`, or Unicode differently. Mitigation: normalize at a trusted boundary, reject ambiguous targets, and check resource access after canonicalization.
- **Mass assignment:** valid JSON includes extra `"role":"admin"` or `"price":0`; binder maps straight onto sensitive entities. Mitigation: input DTOs/allowlists, permission checks, and permitting edits only on published fields.
- **IDOR/BOLA:** body or path contains a valid ID, yet the client lacks authorization for that object. Mitigation: **object-level authorization checks**, not merely syntax validation.
- **Overly verbose errors:** responses leak SQL or stack traces. Mitigation: stable problem type/codes for clients, detailed server logs with correlation IDs and redaction.

**Valid JSON is not trusted data**. Always authenticate tokens, check permissions, and enforce business constraints even after the entire schema passes.

### 11.1. Rejection may happen at the proxy, not the application

If a request is rejected at a CDN/WAF due to oversized headers, a Spring controller may **never receive the request**. If TLS handshake or DNS fails, the client receives no HTTP response from the app either. When analyzing status codes, note **which layer generated the response**, HTTP version, request ID, and selected upstream. Never deduce the failing layer solely from the status code.

### 11.2. Validation must prevent race conditions

Even if an application checks `quantity <= stock`, state can change before writing. Use transactions, conditional updates, DB constraints, or appropriate locks. When a conflict occurs, map the domain exception to `409`/documented code—**never return an unexplained `500` to the client simply because an earlier check passed**.

## 12. Java Spring Boot: example from request to error response

In Spring Boot 3 / Spring Framework 6, an endpoint can cleanly separate **binding**, **validation**, and **domain logic**.

### 12.1. DTO and validation

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

record CreateOrderRequest(
        @NotBlank String sku,
        @NotNull @Min(1) Integer quantity) {
}

record OrderView(String id, String sku, int quantity) {
}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderView created = orderService.create(request);
        return ResponseEntity
                .created(URI.create("/v1/orders/" + created.id()))
                .body(created);
    }
}
```

`OrderService` is an application service you define. This example illustrates **responsibility layers**, not a standalone compilable project without the service and configurations.

- If JSON fails to parse or bind to the DTO, Spring MVC typically uses a **`400`** client error (e.g., `HttpMessageNotReadableException`).
- With `@Valid` and Bean Validation, a bindable request body violating `@NotBlank` or `@Min(1)` normally triggers `MethodArgumentNotValidException` and by default typically receives **`400`** under default MVC configuration.
- The service proceeds to check **inventory, existing orders, authorization, and transactions**. Those failures need dedicated mappings so the client understands accurately.

To use `@Valid` and `jakarta.validation` annotations, the app must declare the corresponding Bean Validation dependencies/provider. No annotation automatically enforces stock rules or manages transactions.

### 12.2. Mapping business conflicts to `409`

Suppose the service throws `OutOfStockException` when current stock cannot meet demand. It can be handled as follows:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorHandler {
    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ProblemDetail> outOfStock(
            OutOfStockException ex) {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setType(URI.create(
                "https://api.example.test/problems/inventory-conflict"));
        problem.setTitle("Inventory conflict");
        problem.setDetail(
                "Current stock is insufficient; refresh the item.");
        problem.setProperty("code", "OUT_OF_STOCK");

        return ResponseEntity
                .status(HttpStatus.CONFLICT)
                .body(problem);
    }
}
```

`OutOfStockException` is a hypothetical application exception. In real responses, Spring supports Problem Details, yet configuring exception handlers and message converters determines exact body formatting and headers. Clients should not depend on localizable `detail` strings; rely on `type` or stable machine codes like `OUT_OF_STOCK`.

**Important practice point:** Do not blindly flip every `@Valid` error from `400` to `422` just to feel “more RESTful.” If choosing `422` for parseable schema errors, define consistent criteria, configure appropriate handlers, and test API-wide behavior. Binding/JSON parse errors should still be distinguished in logs and responses.

### 12.3. Dedicated mapping for HTTP preconditions

`If-Match` is not enforced simply because a controller method has `@RequestHeader("If-Match")`. The service must perform **standard-compliant precondition comparison** together with atomic update control, then respond `412` when the condition fails. If the API requires preconditions and one is missing, `428` can be chosen per contract. Use `409` for state conflicts not expressed via standard preconditions.

## 13. Practice with `curl` in a test environment

The commands below target a hypothetical API at `http://localhost:8080` that you manage. Actual responses depend on how the application defines endpoints, validation, and data state. `curl` usually defaults to POST and computes appropriate `Content-Length` with `--data-binary`; do not specify byte lengths manually.

### 13.1. Schema-valid request

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"p-42","quantity":2}' \
  'http://localhost:8080/v1/orders'
```

The outcome can be `201 Created` if conditions pass; it can also be `409` on an inventory conflict, or `401`/`403` if authentication/authorization fails. **Inspecting the body alone is insufficient to predict the status**.

### 13.2. Malformed JSON

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"p-42","quantity":}' \
  'http://localhost:8080/v1/orders'
```

The server typically returns `400` because the JSON parser fails; the backend may never reach stock checks.

### 13.3. Valid syntax, unreasonable quantity

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"p-42","quantity":-2}' \
  'http://localhost:8080/v1/orders'
```

The body is valid JSON; under default Spring MVC Bean Validation, it may return `400`; if the API explicitly maps validation correspondingly, it may return `422`. Do not write tests asserting “must be `422`” unless the contract specifies it.

### 13.4. Unsupported media type

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/xml' \
  --data-binary '<order><sku>p-42</sku></order>' \
  'http://localhost:8080/v1/orders'
```

Against a JSON-only endpoint, `415` is a common response. Adding `Accept: application/json` will not fix this: `Accept` governs the **response** format.

### 13.5. Checking update preconditions

```bash
curl --http1.1 -i \
  -X PATCH \
  -H 'If-Match: "order-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"deliveryNote":"Giao buổi sáng"}' \
  'http://localhost:8080/v1/orders/o-149'
```

If the ETag has changed, `412` fits. If the API does not support `PATCH` or conditional updates yet, results will differ; consult the endpoint contract. With auth failures, `401`/`403` may also appear before precondition evaluation.

### 13.6. Reading error responses by status and body

When using `curl -i -v`, inspect the **status line**, key headers (`Content-Type`, `WWW-Authenticate`, `Allow`, `Retry-After`), and then problem details content if any. When sharing logs, redact `Authorization`, cookies, verification codes, and personal data.

## 14. Common debugging scenarios

| Symptom | Key investigation steps | Do not jump to conclusions |
|---|---|---|
| `400` even though JSON looks right | Check request-line, `Host`, framing, JSON parsing, and binding; see whether proxy or controller produced the error. | “The business logic must be broken.” |
| `422` on quantity field | Verify JSON parsed, which rule failed, machine error code, and current schema version. | “HTTP request syntax is invalid.” |
| `409` when creating an order | Check stock state, order state, unique constraints, and transaction logs. | “Fixing a JSON brace will solve it.” |
| `412` on PATCH | Compare previous ETag with current `If-Match`; check concurrent updates. | “Retrying verbatim will succeed.” |
| `415` despite `Accept: application/json` | Check **request** `Content-Type` and content coding, and controller `consumes`. | “Accept is JSON so the body must be right.” |
| `405` when calling DELETE | Check route and `Allow`; endpoint may allow only GET/POST. | “The resource doesn't exist.” |
| `401` or `403` | Check auth mechanism, token expiry, and resource permissions. | “Origin/Referer is wrong so let's spoof Host.” |
| Browser reports CORS error | Check preflight, `Access-Control-Allow-*`, and actual network response status. | “The server definitely never received the request.” |
| Timeout or TLS error | Check DNS, handshake, connectivity, upstream, and proxies; there may be no response. | “That's an HTTP `500`.” |

### 14.1. How to log to pinpoint the failing layer

A helpful log entry might look like:

```text
requestId=req-7
method=POST
target=/v1/orders
responseStatus=422
errorCode=INVALID_QUANTITY
validationPath=/quantity
errorLayer=domain-validation
durationMs=12
```

The fields above are an example of **application-designed structured logging**, not standardized HTTP fields. Propagate correlation IDs through proxy layers so you know where responses originated. **Never log tokens, passwords, cookies, card data, or full sensitive request bodies**; apply redaction and restrict log access.

## 15. Scenario exercises with answers

### Exercise 1 — Identify HTTP syntax error

```text
GET /v1/products HTTP/1.1
Host: api.example.test
Host: other.example.test
```

Is this a business error or a request structure error?

**Answer:** An **HTTP/1.1 structural error** due to multiple `Host` fields. The server must return `400 Bad Request`; there is no reason to run product search logic.

### Exercise 2 — Distinguish JSON parsing from schema

Two bodies: A is `{"quantity":}`; B is `{"quantity":-2}`. Which body fails to parse?

**Answer:** A is **syntactically invalid JSON**, typically returning `400`. B **parses cleanly**, yet may violate schema/business rules requiring positive quantities; `400` or `422` depending on contract.

### Exercise 3 — Choosing between `415` and `406`

An API accepts only JSON requests and can return only JSON responses. A client sends `Content-Type: application/xml` and `Accept: application/pdf`. What issues exist?

**Answer:** `Content-Type` is unsupported by the endpoint, so `415` can be an appropriate response. `Accept` also requests a PDF response the endpoint cannot provide, so `406` can fit if processing reaches response negotiation. **There is no mandatory global status priority** when a request fails multiple checks simultaneously; depending on server check order, the client must fix both.

### Exercise 4 — Valid quantity yet exceeds stock

A request sends `{"sku":"p-42","quantity":2}`. Schema passes, yet inventory has one item left. Is the JSON syntactically invalid?

**Answer:** No. This is a **business state conflict**; `409` usually fits, or the API may choose `422` per contract. Ensure stock checking and deduction execute atomically.

### Exercise 5 — ETag mismatch

A client updates an order with `If-Match: "order-v7"`, yet the server currently holds `"order-v8"`. Which code fits better: `409`, `412`, or `422`?

**Answer:** **`412 Precondition Failed`** because the request carries a specific **HTTP precondition** that failed. The client should re-GET the resource and ETag, inspect changes, and submit a new request if still valid.

### Exercise 6 — Must `@Valid` always use `422`?

Spring MVC has a DTO with `@NotBlank` and `@Min(1)`; the JSON request body is valid yet violates the annotations. A client claims “standard HTTP requires `422`” — true or false?

**Answer:** **False.** Spring MVC by default typically returns `400` for `MethodArgumentNotValidException`. HTTP does not mandate `422` for every validation error. An API may choose `422` and configure a dedicated handler if the contract categorizes errors accordingly.

### Exercise 7 — Wrong method on the right resource

`GET /health` succeeds, yet `DELETE /health` is unsupported by the endpoint. The server knows the DELETE method, yet the route forbids it. Which code is appropriate?

**Answer:** **`405 Method Not Allowed`**, and the response must include `Allow` reflecting the resource's state. `501` fits when the server does not generally support or recognize the method's functionality, not merely because this endpoint disallows DELETE.

### Exercise 8 — Response body has error yet HTTP status is 200

An API returns:

```text
HTTP/1.1 200 OK
Content-Type: application/json

{"status":422,"error":"invalid_quantity"}
```

What is wrong with this design?

**Answer:** If the request actually failed and the operation was not performed, HTTP `200 OK` can mislead clients, caches, monitoring, and SDKs into assuming success. Use **the corresponding HTTP status** along with an error-describing body such as Problem Details, rather than reporting failure only inside JSON while claiming HTTP success.

### Exercise 9 — No HTTP status

A client gets a TLS handshake error calling an API. Should this be explained as `400` or `422` because the body was wrong?

**Answer:** No. The TLS handshake happens **before exchanging HTTP requests**. No request may have been parsed by the application server yet, so there is no HTTP status code. Debug certificates, SNI, TLS version, connectivity, and proxy configuration first.

### Exercise 10 — Simultaneous errors

A request has both an expired token and malformed JSON in the body. The server returns `401` instead of `400`. Can we conclude the server violates the spec?

**Answer:** Not from that alone. The server can check authentication before reading/parsing content. Multiple error conditions coexist, and **there is no single mandatory global precedence** across all validation/authentication steps for every server. What matters is a consistent policy, avoiding info leaks, and a status reflecting the rejection step.

## 16. API design and error-testing checklist

| Question | What to verify |
|---|---|
| Are HTTP syntax and content distinguished? | Check request-line, Host, and framing before blaming JSON. |
| Does parsing distinguish media type, decoding, and JSON parsing? | `415` differs from `400` malformed content; `406` applies to response negotiation. |
| Are schema and domain rules clear? | Types, missing/null semantics, bounds, valid states, and cross-field rules. |
| Does status mapping follow a consistent contract? | `400`/`422` for validation, `409` for conflicts, `412` for preconditions, etc. |
| Are authentication and authorization separated? | `401`/`403` are not mixed with schema errors or arbitrary statuses. |
| Are error responses useful and safe? | Stable problem type/error codes, field paths when helpful, no leaked secrets. |
| Are invariants protected under concurrent requests? | Transactions, locks, optimistic concurrency, and DB constraints tested. |
| Do clients know when to retry? | Never retry every `4xx` verbatim; honor `Retry-After`, idempotency, and updated state. |
| Do proxy layers parse identically? | No conflicting `Content-Length`/`Transfer-Encoding`, Host, or target URI handling. |
| Does debugging distinguish HTTP responses from connection errors? | DNS/TLS/timeouts may have no status; correlation logs show rejection source. |
| Do examples and tests verify exact bytes? | `Content-Length` uses UTF-8 bytes; media types match bodies; multi-layer error coverage. |

## Key Takeaways

**“Syntactically invalid”** means a parsing layer cannot validly understand the request under its rules: HTTP syntax/framing, media type, or JSON parser. **“Valid yet failing business rules”** means the request passed those layers, yet violates **data constraints, resource preconditions, permissions, or current state**. Always identify **which layer rejected the request** instead of treating all `4xx` statuses as one error category.

`400` commonly covers malformed requests and many validation errors; `415` covers unsupported content types; `422` covers understood content that cannot be processed; `409` covers state conflicts; `412` covers failed HTTP preconditions. Choose statuses **semantically**, return consistent error responses, and never allow servers to execute mutations when validation, authorization, or transactions are unsafe.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: status codes, methods, conditional requests); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 7396 (*JSON Merge Patch*), and RFC 3986 (*URI Generic Syntax*).
