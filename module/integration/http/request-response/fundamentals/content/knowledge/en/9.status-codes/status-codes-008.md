# 400, 413, 414, 415, and 422: Distinguishing Input and Content Errors

When an HTTP request is rejected, the server can respond with several codes in the **`4xx (Client Error)`** class. Five codes that are very easy to mix up are **`400 Bad Request`**, **`413 Content Too Large`**, **`414 URI Too Long`**, **`415 Unsupported Media Type`**, and **`422 Unprocessable Content`**. All five indicate that the current request cannot be processed as the client wanted, yet **the cause and remediation differ**.

For example, when sending a request to create an order: **malformed JSON syntax** typically yields `400`; a body **exceeding the size limit** fits `413`; a URL with an **overly long query string** fits `414`; a body using an **unsupported media type** fits `415`; valid JSON requesting a negative quantity or an end date earlier than the start date can fit `422`.

This article belongs to the **Status Codes** chapter of HTTP request–response fundamentals. When selecting and analyzing status codes, inspect the full **URL, method, request headers, request body, response headers, response body, HTTP version, and connection**; do not read only the JSON inside the error response.

> **Principle:** The status code should tell you **which part of the request needs fixing**. `400` covers requests invalid at a general/syntax level; `413` checks **request content size**; `414` checks **URI length**; `415` checks the **incoming content format**; `422` checks **instructions inside understood content that cannot be executed**.

## 1. Big Picture: Where Do These Five Errors Live in a Request?

Look at a sample HTTP/1.1 request:

```http
POST /api/orders?source=website HTTP/1.1
Host: api.example.test
Content-Type: application/json; charset=utf-8
Accept: application/json
Content-Length: 44

{"productId":42,"quantity":2,"coupon":"NEW"}
```

Layers to inspect:

| Part of the Request | Example | Related Error Type |
|---|---|---|
| **Request line / URI** | `POST /api/orders?source=website HTTP/1.1` | Overly long URI can lead to **`414`**; invalid request-line syntax can lead to **`400`** |
| **Body-describing headers** | `Content-Type: application/json` | Unsupported media type can lead to **`415`** |
| **Content coding** | `Content-Encoding: gzip` if present | Content coding unsupported by the server can lead to **`415`** |
| **Body size** | `Content-Length` and actual received bytes | Exceeding server limits can lead to **`413`** |
| **Body syntax** | JSON with valid braces, commas, string types | Syntactically broken body can lead to **`400`** |
| **Meaning/instructions inside body** | `quantity: 2`, date rules | Valid syntax with unprocessable instructions can lead to **`422`** |

Quick summary:

| Code | Current Standard Name | Question to Identify | Typical Client Action Needed |
|---|---|---|---|
| **`400`** | Bad Request | Does the request have syntax, framing, or structural errors making the server unable/unwilling to process it? | Fix the request per error details |
| **`413`** | Content Too Large | Is the uploaded content larger than the server allows? | Reduce size, or split if supported by the API |
| **`414`** | URI Too Long | Is the target URI/request-target longer than the server's limit? | Shorten URL/query or use a different endpoint design |
| **`415`** | Unsupported Media Type | Are the media type or content coding of the incoming payload supported? | Fix `Content-Type`/encoding and serialization |
| **`422`** | Unprocessable Content | Does the content have an understood media type and valid syntax, yet its instructions cannot be processed? | Fix business data or conditions reported |

The names `413 Content Too Large` and `422 Unprocessable Content` are the terminology in **RFC 9110**. Older docs, frameworks, or reason phrases may still say `413 Payload Too Large` and `422 Unprocessable Entity`; the numeric codes and standard semantics are what client code should rely on.

## 2. `400 Bad Request`: Request Invalid at the Syntax or Structural Level

`400 Bad Request` indicates the server **cannot or will not process** the request due to something perceived to be a client error. Per HTTP Semantics, examples include **malformed request syntax, invalid request message framing, or deceptive request routing**.

In API applications, `400` is also commonly returned when the server fails to parse a JSON body or request parameters against the contract. However, `400` is a **fairly broad** code; when the exact issue is payload size, URI length, or media type, a more specialized code is usually clearer.

### Example 1: Malformed JSON Syntax

The client sends a JSON body missing a comma:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42 "quantity":2}
```

`{"productId":42 "quantity":2}` is **not valid JSON**. The server can return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Malformed JSON",
  "status": 400,
  "detail": "Missing separator between JSON properties."
}
```

The client must **fix how it serializes** the body, such as using a proper JSON serializer instead of manual string concatenation. Resending the **exact same broken request** will not fix the root cause.

### Example 2: Request with Invalid Framing

In HTTP/1.1, framing defines message and body boundaries. Inconsistent header combinations or malformed request lines can be **rejected by the server with `400`**, closing the connection as well to stay safe. Not every framing error produces a `400` response: when the server cannot parse enough of the message or the connection is already broken, the client may **receive no HTTP status at all**.

In HTTP/2 and HTTP/3, framing happens inside protocol frames and streams; a protocol-layer error can trigger a stream reset or connection error **without any `400`**. Hence, do not equate all transport errors with `400`.

### Must `400` Be Used for All Invalid Business Data?

No. Many APIs use `400` even for syntactically valid payloads with missing or invalid fields; others choose `422` to distinguish "syntax understood, instructions unprocessable." **HTTP does not mandate a single mapping for every application validation rule**. What matters is that the API documents its classification consistently so clients do not misidentify error sources.

## 3. `413 Content Too Large`: Request Content Exceeds Limit

`413` means the server refuses to process a request because the **request content is larger than the server is willing or able to process**. The primary issue is the **size of the sent content**, not the character count of the URL and not necessarily JSON validity.

Suppose the server allows uploads up to **10 MiB**, and the client sends a **25 MiB** file:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 26214400

[25 MiB of binary data — omitted in example]
```

The server can respond:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://files.example.test/problems/upload-too-large",
  "title": "Upload exceeds the allowed size",
  "status": 413,
  "detail": "Maximum size per file is 10 MiB.",
  "maxBytes": 10485760
}
```

`maxBytes` is an **extension field defined by this illustrative API**, not a mandatory HTTP or RFC 9457 field. In practice, limits may apply to **total request content**, individual files in multipart uploads, decompressed payload size, or a combination per system config; clients must consult the **endpoint contract** rather than assuming a single global cap.

### When Does the Server Detect Oversized Payloads?

- If `Content-Length` is present and limits are checked early, the server can detect it from headers alone.
- For streamed requests or unknown lengths, the server may have to **read part of the content** before discovering the threshold was crossed.
- The server may **close the connection** or stop reading further data to conserve resources; closing the connection is permitted by HTTP here, though not always mandatory.

An HTTP/1.1 request with `Expect: 100-continue` can help avoid unnecessary body uploads:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Length: 26214400
Content-Type: application/octet-stream
Expect: 100-continue

```

If it already sees the limit is exceeded, the server can return a **final `413` response immediately**, instead of `100 Continue`. However, clients can begin transmitting the body after a timeout, so never treat `Expect` as a strict guarantee that **zero bytes were sent**.

### Should You Retry After `413`?

**Do not blindly retry the same oversized body.** If the limit is temporary, the server **should** send `Retry-After` per HTTP Semantics:

```http
HTTP/1.1 413 Content Too Large
Retry-After: 120
Content-Length: 0

```

`Retry-After: 120` advises waiting **120 seconds** before retrying; it **does not guarantee** the unchanged request will succeed. If the limit is permanent, reduce payload size, apply server-supported compression, or use **multipart/chunked uploads per the application contract**. Only split the body across multiple requests if the API explicitly defines reassembly; **HTTP `chunked` transfer coding by itself does not bypass content size limits**.

## 4. `414 URI Too Long`: Target Address Too Long

`414` occurs when the server refuses to service the request because the **request-target/URI is longer than the server is willing to interpret**. The problem lies in the **path, query string, or target address components**, not the body size.

For example, an application packs thousands of IDs into the query string:

```http
GET /api/products?ids=1,2,3,4,5,...,99999 HTTP/1.1
Host: api.example.test

```

This is a shorthand example; when an actual URI exceeds the server/proxy limit, you may receive:

```http
HTTP/1.1 414 URI Too Long
Content-Type: application/problem+json

{"title":"URI too long","status":414,"detail":"Query exceeds the allowed limit."}
```

There is no **universal maximum URL byte count across all servers/clients** imposed by `414`. Practical limits can come from browsers, reverse proxies, CDNs, gateways, applications, or HTTP servers.

### Common Causes

1. Packing too many search parameters or filters into a `GET` query.
2. Putting large JSON payloads in the URL instead of the body when an API is designed for body payloads.
3. A redirect bug repeatedly appending parameters across hops, such as chaining `next` parameters.
4. Malformed URI construction from repeated path prefixes or improper encoding.

Solutions depend on the API contract: shorten filters, pass a reference ID to a saved query set, split requests, or design a **`POST` search endpoint with a JSON body** when complex payloads are needed. Switching from `GET` to `POST` **changes method semantics, caching, and request safety**; never just switch the client method when the server has no matching endpoint.

### Distinguishing `414` from `413` and `431`

| Issue | Code to Consider | Example |
|---|---|---|
| **Target URI too long** | **`414 URI Too Long`** | `/search?q=...` with an overly long query |
| **Request content too large** | **`413 Content Too Large`** | 25 MiB file upload body when limit is 10 MiB |
| **Request header fields too large** | **`431 Request Header Fields Too Large`** | Oversized cookies or token headers exceeding limit |

A request can simultaneously have a long query and a large body; a server/proxy can reject early at whichever check runs first. There is no universal rule that every server checks `414` before `413`.

**Caching note:** `414` is among the status codes cacheable under **heuristic freshness** when HTTP caching rules allow, though many real-world error responses disable caching. If you raise URL limits or redesign endpoints, account for caches/proxies if `414` responses were stored.

## 5. `415 Unsupported Media Type`: Unsupported Content Format

`415` indicates the server refuses the request because the **request content** uses a format or encoding unsupported for that resource/method. The cause is typically identified via `Content-Type` or `Content-Encoding`, or sometimes by direct inspection of the data.

### Example 1: API Expects JSON, Client Sends Plain Text

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

productId=42&quantity=2
```

If the endpoint requires `application/json` and does not support `text/plain`, the server can return:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "This endpoint requires Content-Type: application/json."
}
```

The client must fix **both the header and the actual payload**, not merely slap an `application/json` label onto data still formatted as `productId=42&quantity=2`.

Example valid request:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"productId":42,"quantity":2}
```

### Example 2: Valid JSON, Unsupported Content Coding

`Content-Type` describes the **media type**, while `Content-Encoding` describes the **content codings** applied to it:

```http
POST /api/imports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: br

[JSON body compressed with Brotli — omitted]
```

If the server only supports uncompressed or `gzip` request content, it can return `415` because **content coding `br` is unsupported**, even though `application/json` is right. Per HTTP Semantics, if the cause of `415` is an **unsupported content coding**, the server **should** include an `Accept-Encoding` response header listing acceptable request content codings, when appropriate.

### `415` vs. `406 Not Acceptable`

Two request headers that are very easy to confuse:

| Request Header | Refers To | Example and Potential Error |
|---|---|---|
| **`Content-Type`** | What media type is the **body the client is sending**? | `text/plain` sent to a JSON-only endpoint → may yield **`415`** |
| **`Content-Encoding`** | How was the sent body content-coded? | Server cannot decode the content coding → may yield **`415`** |
| **`Accept`** | Which media type does the client **want in the response**? | Only accepts `application/xml` while server has no matching representation → may yield **`406`** |
| **`Accept-Encoding`** | Which **response content coding** does the client accept? | Governs response content coding negotiation, does not itself trigger `415` for request payload |

Put differently: **`415` inspects what the client sends in**, while **`406` inspects what representation the client wants back**. Both involve *content negotiation*, but they do not substitute for one another.

### Does Missing `Content-Type` Automatically Mean `415`?

Not every request without `Content-Type` is wrong. A `GET` usually carries no body and needs no `Content-Type`. For a `POST` with a body, an API may require an explicit media type; if the media type cannot be determined or is not accepted, `415` can be appropriate. Always check **endpoint conventions, actual payload, and server support**.

## 6. `422 Unprocessable Content`: Valid Syntax, Unprocessable Instructions

`422` indicates that the server **understands the media type of the request content**, and the **syntax of the content is correct**, yet it **cannot process the instructions contained within it**. A classic example is structurally valid data violating business rules so the requested operation cannot be carried out.

### Example: Valid JSON, Invalid Quantity

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json

{"productId":42,"quantity":-3}
```

The body above **is valid JSON**: the server parses it and understands `quantity`. However, the API requires product quantities to be positive; creating an order with quantity `-3` violates business logic. The server can respond:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Cannot create an order with the provided data.",
  "errors": [
    {"field":"quantity","message":"Quantity must be greater than 0."}
  ]
}
```

`errors` and the `field`/`message` structure are **extension fields chosen by this illustrative API**, not a mandatory template for `422`. An API should publish its contract so clients know how to display per-field errors.

### More Examples of Content Errors

| Syntactically Valid Request Content | Reason It Cannot Be Processed | Potentially Suitable Code |
|---|---|---|
| `{"startDate":"2026-12-31","endDate":"2026-01-01"}` | Reversed date range | `422` |
| `{"quantity":0}` | Business rule requires quantity greater than 0 | `422` |
| `{"email":"not-an-email"}` | Field value format fails application rule | `422` or `400` per validation contract |
| `{"currency":"XYZ"}` | Currency code not accepted by business rules | `422` if content syntax and media type are valid |

**`422` is not mandatory for every validation error.** Many frameworks/APIs return `400` for missing or invalid fields; others use `422` to highlight that **the request content parsed cleanly yet its instructions cannot be processed**. The choice is an API design convention that must be consistent and documented.

### `422` vs. `409 Conflict` and `412 Precondition Failed`

Do not dump every business failure into `422`:

- **`409 Conflict`:** The request conflicts with the **current state of the resource**, such as a duplicate resource name or two operations clashing over state, depending on how the API chooses to model it.
- **`412 Precondition Failed`:** An HTTP precondition sent by the client failed, such as `If-Match: "revision-2"` when the resource is already at revision 3.
- **`422 Unprocessable Content`:** The server understands the media type and syntax of the **request content**, yet **the instructions inside cannot be executed**.

For example, `PUT /profiles/7` sending a stale `If-Match` is more accurately described by `412` than a generic validation error. If the body contains `{"age":-10}` with no resource state conflict, `422` can be a clear fit.

## 7. Workflow for Determining the Right Code

When a server receives a request, it may inspect multiple layers. Below is a **pedagogical decision chart**, not a strict requirement that every server evaluate checks in this exact order:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B{Request or message syntax invalid?}
    B -->|Yes| C[400 Bad Request]
    B -->|No| D{URI exceeds length limit?}
    D -->|Yes| E[414 URI Too Long]
    D -->|No| F{Request content too large?}
    F -->|Yes| G[413 Content Too Large]
    F -->|No| H{Media type or content coding unsupported?}
    H -->|Yes| I[415 Unsupported Media Type]
    H -->|No| J{Content syntax valid?}
    J -->|No| C
    J -->|Yes| K{Instructions in content unprocessable?}
    K -->|Yes| L[422 Unprocessable Content]
    K -->|No| M[Evaluate method, permissions, resource state, and outcome]
```

In practice, a request may have **multiple issues simultaneously**. For example, if a body is both huge and not JSON, a gateway might detect size and return `413` before the app inspects media type; another app might check `Content-Type` first and return `415`. The returned HTTP code reflects **the issue that triggered rejection per the server's evaluation**, not proof that no other errors exist.

### Comparing Five Requests Side by Side

Suppose `POST /api/orders` expects JSON, limits bodies to 1 MiB, and enforces a URI limit:

| Sample Request | Primary Error | Expected Code Under Example Contract |
|---|---|---|
| `Content-Type: application/json`, body `{"sku":"A" "quantity":2}` | Missing JSON comma | **`400`** |
| `Content-Type: application/json`, valid body of 3 MiB | Content exceeds 1 MiB limit | **`413`** |
| `POST /api/orders?tracking=<extremely-long-string>` | URI exceeds limit | **`414`** |
| `Content-Type: text/plain`, body `sku=A;quantity=2` | Unsupported media type | **`415`** |
| `Content-Type: application/json`, body `{"sku":"A","quantity":-2}` | Instructions violate business rules | **`422`** |

Each row assumes **a single dominant error** and an endpoint following the stated classification. There is no universal guarantee that every API returns these exact codes for all sample inputs.

## 8. Request Line, Headers, Body, and HTTP Versions

To debug error codes, identify which protocol layer carries the data:

```http
POST /api/orders?campaign=spring HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: identity
Accept: application/json

{"productId":42,"quantity":2}
```

In **HTTP/1.1**, the request line contains the method and request-target; headers precede the blank line; the body follows. `Content-Length`, when present, must align with actual framing. HTTP/1.1 also supports `chunked` transfer coding when total length is not known upfront. **`chunked` is transport framing**—it does not make an oversized body acceptable to the server.

In **HTTP/2 and HTTP/3**:

- Method and URI are represented via pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`; there is no plain-text HTTP/1.1 request line.
- Content flows over protocol frames/streams; HTTP/1.1 `chunked` transfer coding is not used.
- Response status codes are conveyed via `:status`, such as value `415`, rather than literal `HTTP/1.1 415 Unsupported Media Type`.
- **The semantics of `400`, `413`, `414`, `415`, and `422` are preserved.** Some HTTP/2/3 framing or header errors may trigger **stream or connection errors** without an HTTP response.

Traffic may also pass through a **CDN, reverse proxy, API gateway, and application**. A gateway can reject an overly long URL or oversized payload before the request ever hits the application. Therefore, when debugging, identify **which component actually generated the response**.

### Content Negotiation: Inspect Both Outbound and Inbound Directions

A client might send:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/xml

{"productId":42,"quantity":2}
```

If the server accepts JSON input yet has no XML representation for the response, the issue may be **`406 Not Acceptable`**, depending on server content negotiation policy. **Do not infer `415` just because `Accept` asks for a media type the server cannot serve.** `415` concerns the **format/content coding of the inbound request**; `406` concerns the **format of the response the client wants**.

## 9. Designing Actionable Error Responses with Problem Details

Returning just the status code is minimally valid in many cases, yet APIs are far more helpful when they include **structured error info**. RFC 9457 defines the **`application/problem+json`** media type, helping clients distinguish error categories and explain them to users.

Example returning `422`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order data cannot be processed",
  "status": 422,
  "detail": "Order data does not satisfy business rules.",
  "instance": "/api/orders/requests/req-8f2",
  "errors": [
    {"field": "quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Components:

| Field | Meaning |
|---|---|
| `type` | URI identifying the **problem type**; if the app hosts docs, that URI may lead to remediation docs |
| `title` | Short, relatively stable summary for the problem type |
| `status` | HTTP code describing the problem; should match the response status code |
| `detail` | Human-readable explanation for this specific occurrence |
| `instance` | URI referencing the **specific occurrence**, if provided by the API |
| `errors` | **API-specific extension field**, such as a list of validation errors |

**Not every `400`–`422` response must use Problem Details.** APIs can use another documented error schema. If using Problem Details, avoid leaking sensitive information such as tokens, stack traces, internal filesystem paths, unauthorized account details, or uploaded file content.

### Examples of Useful Details per Code

| Code | Error Info to Include | Action User/Client Can Take |
|---|---|---|
| `400` | Location or cause of malformed request, if safe to disclose | Fix JSON/parameter/header syntax |
| `413` | Size limit and supported upload methods | Shrink payload or pick an appropriate upload mechanism |
| `414` | Which URI component exceeded limits, if shareable | Shorten query or switch to an endpoint with a body |
| `415` | Supported request media types/content codings | Resend in a valid format and encoding |
| `422` | Fields/instructions failing business constraints | Fix values, date ranges, or data |

## 10. Writing Client Code That Handles Each Error by Cause

With browser `fetch()`, **receiving HTTP `4xx` does not automatically reject the Promise**. Code must check `response.ok` or `response.status` and handle each error specifically. Promises generally reject when no usable response arrives, such as network failures or CORS blocks.

```js
async function createOrder(order) {
  let response;

  try {
    response = await fetch('/api/orders', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/problem+json, application/json'
      },
      body: JSON.stringify(order)
    });
  } catch (networkError) {
    throw new Error('Did not receive an HTTP response: ' + networkError.message);
  }

  const contentType = response.headers.get('Content-Type') || '';
  let details = null;

  // Example API may return error JSON, while still permitting empty bodies.
  if (contentType.includes('json')) {
    const raw = await response.text();
    if (raw) {
      try {
        details = JSON.parse(raw);
      } catch {
        details = { detail: 'Error response did not contain valid JSON.' };
      }
    }
  }

  if (response.ok) {
    // 201 often has a body, though not required;
    // this example returns metadata for further application handling.
    return { status: response.status, details };
  }

  const reason = details?.detail || details?.title || 'Request failed';

  switch (response.status) {
    case 400:
      throw new Error('Check request syntax: ' + reason);
    case 413:
      throw new Error('Content exceeds limit: ' + reason);
    case 414:
      throw new Error('URI too long: ' + reason);
    case 415:
      throw new Error('Unsupported content format: ' + reason);
    case 422:
      // Can extract details.errors to show per-field validation messages.
      return { status: 422, validationErrors: details?.errors || [], reason };
    default:
      throw new Error('HTTP ' + response.status + ': ' + reason);
  }
}
```

This is a **status-branching example**, not a full client library: it does not cover every success body type, charsets/special media types, retries, authentication, or error reporting policies. In production, rely on the **API's response schema** rather than assuming every JSON response includes `detail` or `errors`.

### Why Not Retry the Same Request on `4xx`?

Typically these codes indicate **an issue requiring changes to the request**:

- For `400`, fix syntax or request structure.
- For `413`, shrink size or wait per `Retry-After` **if the failure is temporary and the server gave guidance**.
- For `414`, shorten the URI or change how the request is expressed per API.
- For `415`, fix serialization/media type/content coding.
- For `422`, fix business instructions/data.

Retrying the exact same request merely adds useless load. With side-effecting methods like `POST`, also consider whether the server may have executed part of the work prior to failure or connection drop; never blindly auto-retry when **no response was received**.

## 11. Server Responsibilities: Validate at the Right Layer and Publish Limits

A server/API can split validation into layers:

1. **Gateway and HTTP parser:** Check HTTP syntax, URI, framing/headers. Malformed requests can be rejected before reaching the application.
2. **Resource limits:** Cap URI, headers, and request content; distinguish `414`, `431`, and `413`.
3. **Content format:** Check `Content-Type`, `Content-Encoding`, and decoding capability; return `415` when unsupported.
4. **Parsing:** Convert bytes to JSON/XML/form per supported format; broken syntax can return `400`.
5. **Business validation:** Evaluate instructions inside understood content; if unprocessable, use `422` or another fitting code.
6. **Resource state, permissions, and preconditions:** Also check `401`/`403`, `404`, `409`, `412`, and others where appropriate.

These steps form a **model for picking accurate codes**, not a mandatory execution sequence. A server can short-circuit as soon as it spots a problem and avoid reading unbounded bodies just to collect more errors.

### Do Not Confuse Client Errors with Server Errors

If the backend fails due to a bug or a downstream outage, **`500`, `502`, `503`, or `504`** can describe it far better. Do not return `400` or `422` just to force "every failed request into `4xx`." Conversely, unparseable JSON is normally not `500` once the server identifies a malformed request.

### Keep Limits and Error Responses Consistent

If a reverse proxy caps bodies at 5 MiB while API docs advertise 20 MiB, users may hit `413` at the proxy without seeing the application's designed JSON error. Align limits across layers, document them for clients, and strive to emit structured error responses from front-end proxies where supported.

For `415`, document **supported request media types** and compression/encoding rules. For `422`, document key field rules, stable error codes, and display patterns; avoid relying solely on free-form error text for client branching.

## 12. Hands-On Practice with `curl` and Developer Tools

`example.test` URLs are **illustrative**; replace them with real APIs and matching limits. Not every server returns these exact codes if its endpoint contract differs.

```bash
# 400: malformed JSON syntax (missing comma between two fields).
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: application/json' \
  --data '{"productId":42 "quantity":2}'

# 413: send a file large enough to exceed the endpoint limit (prepare large.bin).
curl -i https://files.example.test/api/uploads \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @large.bin

# 414: illustrative long-query URI; exact length triggering 414 depends on server.
curl -i 'https://api.example.test/api/search?q=very-long-search-string'

# 415: send text/plain to an endpoint supporting only JSON.
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: text/plain' \
  --data 'productId=42&quantity=2'

# 422: valid JSON, yet quantity violates business rules.
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: application/json' \
  --data '{"productId":42,"quantity":-3}'
```

Run `curl -v` to inspect the request line, headers, connection, upload progress, and actual response. If the API requires tokens, include proper auth. Never commit real tokens into documentation or shared logs.

### Comparing in the Network Tab

| Observation | Questions to Ask |
|---|---|
| **Request URL / Method** | Was the URI constructed too long? Does the API support that method? |
| **Request Headers** | Are `Content-Type`, `Content-Encoding`, and `Accept` used for their right roles? |
| **Request Payload** | How many bytes long is the actual body? Is the JSON syntactically valid? |
| **Status / Response** | Is the error code `400`, `413`, `414`, `415`, or `422`? Are per-field details present? |
| **Server / proxy / timing** | Was the error returned by the gateway or the app? Did the upload body finish sending? |
| **Console / transport** | Was a real HTTP response received, or did DNS, TLS, CORS, or a disconnect abort it? |

Specifically, if a browser reports a **CORS error**, JavaScript may be blocked from reading the body/status even though the server emitted an HTTP response on the wire. Never conclude the server returned `400` or `500` solely from a `fetch()` console error.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`400` is the code for every input error." | `400` is general; `413`, `414`, `415`, and `422` clarify distinct causes. |
| "JSON with `quantity: -1` is always `400`." | If **JSON syntax is valid** yet business rules reject it, `422` may fit; an API may document using `400` instead. |
| "`413` means the URL is too long." | `413` refers to **request content**; an overly long URI is `414`. |
| "`414` enforces one standard URL length limit across all browsers." | Limits depend on servers/clients/proxies; HTTP sets no single limit for all environments. |
| "`415` means the server cannot produce JSON requested by `Accept`." | `415` concerns **what the client sends**; response content negotiation typically involves `406`. |
| "Just changing `Content-Type` to JSON fixes `415`." | The body must also be **serialized in the format** declared by the header. |
| "Sending a `gzip` body is guaranteed to be supported by servers." | Request content codings can be rejected with `415` if unsupported. |
| "`422` means the JSON has a syntax error." | Broken syntax generally yields `400`; `422` assumes valid media type/syntax with unprocessable instructions. |
| "`422` must be used for every business error." | Resource state conflicts can fit `409`; failed HTTP preconditions can fit `412`. |
| "If you hit `413`, just retry forever." | Usually you must **reduce payload size**; only retry with control when temporary and justified. |
| "An upload failure on the client proves the server returned `413`." | Network/TLS/CORS failures or early disconnects can leave **no readable status**. |

## 14. Self-Check Scenarios

**Scenario 1 — Broken JSON.** A client sends `Content-Type: application/json` with body `{"name":"An",}`. The server reads the body and spots the trailing comma. Which code fits?

**Explanation:** **`400 Bad Request`**, because the body does not have valid JSON syntax.

**Scenario 2 — Upload limit.** An API caps uploads at 8 MiB; the client sends a 20 MiB file to the upload endpoint. URI and media type are valid. Which code clearly reflects the cause?

**Explanation:** **`413 Content Too Large`**. The client must shrink the payload or use an API-supported upload mechanism.

**Scenario 3 — Query carrying tens of thousands of IDs.** Client sends `GET /products?ids=...` with an overly long URI and empty body. Use `413` or `414`?

**Explanation:** **`414 URI Too Long`**, because the URI itself is the problem, not request content.

**Scenario 4 — Sending XML to a JSON-only API.** Client sends a well-formed XML body with `Content-Type: application/xml`, yet the endpoint only accepts `application/json`. Choose `400` or `415`?

**Explanation:** **`415 Unsupported Media Type`** clearly reflects that the incoming payload's media type is unsupported.

**Scenario 5 — Parsed JSON violates business rules.** Client sends `{"startDate":"2026-12-31","endDate":"2026-01-01"}`. The endpoint understands both fields yet disallows reversed date ranges. Which code to consider?

**Explanation:** **`422 Unprocessable Content`** if the API distinguishes understood-content validation from syntax errors.

**Scenario 6 — Desired response format.** Client sends valid JSON with `Accept: application/xml`; the server handles JSON requests yet only returns JSON and has no XML variant. Is this `415`?

**Explanation:** **Not necessarily.** If it cannot supply a response matching `Accept` and chooses to error, **`406 Not Acceptable`** fits better. `415` relates to **request content** format/coding.

**Scenario 7 — Oversized cookie.** The URL is a few characters and the body is tiny, yet `Cookie` exceeds the header limit. Pick `413`, `414`, or `431`?

**Explanation:** **`431 Request Header Fields Too Large`** is the dedicated code for oversized request headers.

**Scenario 8 — Very early upload rejection.** Client sends headers with `Expect: 100-continue` and an oversized `Content-Length`. The server returns `413` before the client sends the body. Is this abnormal?

**Explanation:** No. The server can reject early based on size; `100 Continue` is not required before `413`.

**Scenario 9 — Two errors at once.** A request has malformed JSON syntax and an oversized body. The server returns `413`. Does this prove the JSON is valid?

**Explanation:** No. The server may check size first and **never parse the JSON**. One status code does not imply every other layer passed.

**Scenario 10 — No HTTP status received.** A `fetch` client rejects when TLS fails before sending the request. Can we assert the response was `400`?

**Explanation:** No. That is a connection establishment failure, where **no HTTP response may exist at all**.

## 15. Summary of Decisions and Debugging

| When You See… | Check First… | Usually Need to Fix… |
|---|---|---|
| **`400`** | Request syntax, JSON, framing, and input params | How the request is constructed structurally |
| **`413`** | Content byte count, proxy/server limits, upload policy | Body size or upload mechanism |
| **`414`** | URI, query string, URL/redirect concatenation bugs | Request-target length or endpoint design |
| **`415`** | `Content-Type`, `Content-Encoding`, serialization | Format of the outbound payload |
| **`422`** | Instructions inside parsed content, data rules | Field values and business constraints |

When analyzing a rejected request, proceed in order: **method + URL → request headers → payload size/body → status code → response error details → server layer emitting the error**. Use specialized codes when they clearly describe the situation and document them consistently for clients. That prevents wasted retries, improves error feedback, and preserves clean client–server communication semantics.

### References

- [RFC 9110 — `400 Bad Request`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.1): request syntax, framing, and issues causing server rejection.
- [RFC 9110 — `413 Content Too Large`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.14), [`414 URI Too Long`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.15), [`415 Unsupported Media Type`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.16): definitions and behavior for request content, URI, and content format/coding.
- [RFC 9110 — `422 Unprocessable Content`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.21): understood media type/syntax with unprocessable instructions.
- [RFC 9110 — `406 Not Acceptable`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.7) and [`431 Request Header Fields Too Large`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.31): adjacent codes to distinguish.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): structured error format `application/problem+json`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): caching responses, including rules regarding caching error statuses.
