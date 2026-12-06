# Choosing Response Bodies for Success, Empty Results, and Errors

## 1. The response body is an API contract decision

When integrating two systems, a client does not merely need to know whether an endpoint returned HTTP `200` or `404`. It must also know **whether a body is present**, what representation type it contains, its data schema, and what an empty result signifies. Inconsistent design causes clients to fail parsing, display wrong states, or resend an already-completed transaction.

Consider an orders API across three scenarios:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-1042","status":"paid"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://api.example.org/problems/order-not-found","title":"Order not found","status":404}
```

All three responses can be valid, yet they **are not interchangeable**: the first is a single order, the second is a result set with zero elements, and the third reports that the server did not find or chooses not to disclose the requested resource.

In the `INTEGRATION_API_FUNDAMENTALS` module and the **HTTP Status Codes and Response Metadata** chapter, the goal is designing APIs as **communication contracts between systems**: status codes, headers, bodies, and business semantics must align. This lesson focuses on selecting bodies for **success with data**, **success without data**, **empty results**, **errors**, and **unfinished operations**, while weighing security, reliability, performance, and compatibility.

## 2. Distinguishing HTTP status, message content, and business data

An HTTP response typically carries a **status code**, **header fields**, and, when permitted and sent, **message content**. In HTTP/1.1, content follows the header section and a blank line; HTTP/2 and HTTP/3 use frames/streams while preserving status, header, and content semantics.

| Component | Question answered | Example |
| --- | --- | --- |
| **HTTP status** | Under what HTTP outcome was the request processed? | `200 OK`, `201 Created`, `204 No Content`, `404 Not Found`. |
| **Response headers** | What media type is the content, is it cacheable, where is the new resource? | `Content-Type`, `Location`, `ETag`, `Cache-Control`. |
| **Response content/body** | Which resource representation or error details are sent? | Order JSON, JSON array, Problem Details, PDF. |
| **Business state in body** | What business state is the resource or workflow currently in? | `"status":"processing"`, `"status":"paid"`. |

Never confuse the two meanings of `status`: `HTTP 200` can describe a successful request to **read a job's status**, while the body reports that the job `failed`. Conversely, if a request to **execute a transaction** is rejected immediately for invalid data, returning `200` with `{"success":false}` strips away the HTTP error semantics that clients and gateways rely on.

### 2.1. “No body” is not the same as empty JSON

| Received outcome | Content present? | Typical meaning |
| --- | --- | --- |
| `204 No Content` | **No** | Operation succeeded, yet no representation is sent in the response. |
| `200 OK` + `[]` | **Yes** | A valid collection/list containing **0 items**. |
| `200 OK` + `{}` | **Yes** | A valid JSON object with no properties; check whether schema permits it. |
| `200 OK` + `null` | **Yes** | JSON null value; clearly define what it represents. |
| `200 OK` + `""` | **Yes** | A valid JSON string of length 0. |
| `200 OK` with 0-byte body | No content bytes to parse | For a JSON API, this is **not** JSON `null` or `[]`; `response.json()` may throw. |
| `404 Not Found` + Problem Details | **Yes** | Target resource not found/undisclosed, accompanied by error info. |

An API should not arbitrarily swap `[]` for `204`, or swap `404` for `200` + `null`, if doing so forces clients to reinterpret the contract. **Empty** is a property of data; **no content** is a property of the response; **nonexistent** is the state of the requested resource.

## 3. Body selection diagram from request semantics

```mermaid
flowchart TD
    A["Receive authenticated/validated request"] --> B{"HTTP outcome?"}
    B -->|Succeeded| C{"Operation completed?"}
    C -->|No, accepted for processing| D["202 Accepted + tracking info if contract specifies"]
    C -->|Yes| E{"Request reads a result set?"}
    E -->|Yes, even if empty| F["200 OK + collection representation, e.g. []"]
    E -->|No| G{"Need to return a representation?"}
    G -->|Yes| H["200 / 201 + body and appropriate Content-Type"]
    G -->|No| I["204 No Content or other matching success code"]
    B -->|Resource not found| J["404, error body if appropriate"]
    B -->|Validation/conflict/permission| K["4xx + structured error info if appropriate"]
    B -->|Server/upstream fault| L["5xx + safe info, possibly gateway-generated"]
```

This diagram is a **design guide**, not an algorithm covering every HTTP status. Responses like `HEAD`, `304 Not Modified`, `206 Partial Content`, and `3xx` follow distinct rules. Before selecting a body, clarify how the resource and method are defined in the contract.

Quick decision table:

| Scenario | Typically appropriate status | Body to choose | Notes |
| --- | --- | --- | --- |
| GET an existing resource | `200` | Object or representation per media type | Conform to published schema. |
| GET collection with zero items | `200` | `[]` or envelope `{"items":[]}` | Never confuse with a nonexistent collection URI. |
| POST finishes creating resource | `201` | May return representation; optional | Should advertise new URI via `Location` when appropriate. |
| POST accepts unfinished job | `202` | Status/job ID info if possible | Never promise the job already succeeded. |
| PUT/PATCH succeeds, need fresh representation | `200` | Updated representation | Useful when client needs server-normalized data immediately. |
| PUT/PATCH/DELETE succeeds, no representation needed | `204` | **No body** | Client must not attempt JSON parsing. |
| GET nonexistent resource | `404` | Error info if appropriate | May follow resource-hiding security policies. |
| Invalid request, conflict, missing permission | Appropriate `4xx` | Problem Details if supported | Use stable code/type. |
| Server or gateway fault | Appropriate `5xx` | Safe error, may differ from backend schema | Never expose stack traces or internal details. |

## 4. Success reading a single resource: 200 + representation

For `GET /v1/orders/ORD-1042`, the client needs data to display status, verify totals, and drive workflows. If the order exists and the caller has permission:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1042-v7"
Cache-Control: private, no-store

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "currency": "VND"
}
```

**What to do:** return a meaningful representation with clear field names, types, units, and nullability. If `status` is an enum, document which values clients must handle. If monetary amounts use minor units or integer VND, state that explicitly in the contract.

**What not to do:** return `200 OK` without JSON when docs promise a required object; or return `{"error":"not-found"}` inside a `200` body when the resource was genuinely not found.

### 4.1. A body is a representation, not necessarily a database row

The provider may add computed fields, strip sensitive columns, and map internal models to public models. Clients **must never** assume every database column is present. A well-designed representation fits consumer needs while hiding volatile internals, allowing the API to evolve without breaking integrators.

### 4.2. 200 with business status `failed` can still be right

Consider `GET /v1/report-jobs/JOB-17`:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "JOB-17",
  "status": "failed",
  "failureCode": "SOURCE_DATA_UNAVAILABLE"
}
```

HTTP `200` is **correct** because reading the job resource succeeded. Job `failed` is the **business state of the resource**; the client must read it. Had the initial `POST /report-jobs` request been rejected immediately for invalid input, an HTTP error response like `400`/`422` would have been appropriate.

## 5. Empty list results: return a valid collection

A frequently confused case is a query returning zero items:

```http
GET /v1/orders?status=cancelled HTTP/1.1
Host: api.shop.example
Accept: application/json
```

If `/v1/orders` is a valid collection and zero orders match the filter, the easiest model is usually:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

Or a **consistent envelope**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": 1,
  "pageSize": 20,
  "totalItems": 0
}
```

Envelopes help when clients need pagination, links, metadata, sorting, and schema extensibility. Still, **pick one representation contract and keep it consistent**. Never toggle dynamically between `[]` and `{"items":[]}` based on item count: clients require a predictable schema.

### 5.1. Why not return 404 by default?

`GET /v1/orders?status=cancelled` asks for a **result set**; an empty set is a valid answer. Having zero items does not mean the collection URI `/v1/orders` does not exist. `404` fits when the **target resource** itself is not found or disclosed, such as `GET /v1/orders/NONEXISTENT-ID`.

Further examples:

| Request | Explanation | Usually sensible contract |
| --- | --- | --- |
| `GET /v1/products?category=unknown` | Collection exists; filter matches 0 products. | `200` + `[]`. |
| `GET /v1/products/PR-404` | Product ID does not exist. | `404` + error if appropriate. |
| `GET /v1/users/U-1/orders` | User exists and is permitted, has no orders yet. | `200` + `[]`. |
| `GET /v1/users/MISSING-USER/orders` | Parent user does not exist or is undisclosed. | `404` per resource/permission model. |
| `GET /v1/orders?page=100` | Page beyond available data yet parameter is valid. | Usually `200` + `[]`, unless contract specifies page error. |
| `GET /v1/orders?page=-1` | Invalid parameter. | `400` or matching validation error; never silently return `[]`. |

Policies for out-of-range pages, missing parents, or hidden resources must be **written down explicitly**, because some APIs intentionally return `404` for unauthorized resources to limit information leakage.

### 5.2. Never disguise errors as empty results

If the database fails, downstream times out, or the user lacks permissions, returning `200` + `[]` tricks consumers into thinking zero records exist. That is dangerous for inventory decisions, finance, or data synchronization.

**Rule:** an empty collection describes only a **successful query with zero matching items**. When the system cannot execute the query, return an appropriate error or status per contract.

## 6. 204 No Content: succeeded without needing a representation

`204 No Content` states the server completed the request successfully and **there is no response content**. Example:

```http
DELETE /v1/drafts/D-19 HTTP/1.1
Host: documents.example.org
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 204 No Content
Date: Fri, 27 Nov 2026 09:30:00 GMT
```

**Do not append** `{}`, `null`, JSON empty string `""`, or message lines after the headers. In HTTP/1.1, a `204` response ends at the header section and must contain no message content. Avoid sending `Content-Length` in `204`; HTTP forbids sending this field in `204` responses.

### 6.1. When 204 fits

- **DELETE** finished, no need to return a representation of the deleted data.
- **PUT/PATCH** succeeded, client already knows target state and needs no fresh representation.
- An operation confirmed successful by contract without producing return data.

With `PUT/PATCH`, a `204` can carry useful metadata such as a validator if supported by the server and compliant with HTTP semantics. Yet `204` is **not a way to express “no data found”** or “job is running”.

### 6.2. 204 vs. 200 and 202

| Scenario | Consider | Why |
| --- | --- | --- |
| PATCH finishes updating and returns server-normalized representation | `200` + JSON | Client needs current data. |
| PATCH finishes updating, representation not needed | `204` | No body per contract. |
| DELETE executed, no new content | `204` | Expresses success without content. |
| DELETE accepted for later processing, unfinished | `202` + status/operation ID if present | `204` would falsely imply completion. |
| GET collection with 0 items | Usually `200` + `[]` | An empty set is still a valid collection representation. |

**Do not use `204` just to save a few bytes of JSON** if it forces every consumer to add a special branch for collections when `[]` offers a stable schema.

### 6.3. 205 Reset Content, HEAD, and 304 also have no content

- **`205 Reset Content`**: server completed the request and wants the user agent to reset its input view to its pre-submission state; server **must not generate content** in the response. Never swap `204` and `205` casually; their meanings differ.
- **`HEAD`**: response has no content, even when status is `200`; headers describe the representation a corresponding GET would return.
- **`304 Not Modified`**: response to conditional request with cache validator, **has no content**; reuses cached representation per rules.
- **`1xx`**: interim informational responses, **carry no content** and are not final outcomes.

A bodyless `200` for HEAD **does not permit** a `200` for GET to silently drop a promised representation.

## 7. POST, PUT, and PATCH: when to return data on success?

### 7.1. POST creating a resource: 201 Created

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"items":[{"sku":"SKU-01","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-1042
Content-Type: application/json

{
  "id": "ORD-1042",
  "status": "created",
  "links": {"self":"/v1/orders/ORD-1042"}
}
```

`201` reports the request succeeded and created a resource. Returning a body is a **contract choice**, not mandatory for every `201`. When present, a body lets the client grab IDs, status, and links without an extra GET. If returning only `Location` with no body, document it clearly.

For side-effecting creations, returning `201` when the response arrives does not solve **responses lost after server commit**. You still need idempotency, external business references, or outcome lookup.

### 7.2. POST yielding immediate results without creating a resource

`POST` may perform a calculation or an API-defined operation. If it completes and returns a result, `200 OK` with a fitting representation works:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"quotedPrice":125000,"currency":"VND","expiresAt":"2026-11-27T10:00:00Z"}
```

Not every POST has to return `201`; resource-creation semantics differ from request-processing-and-result semantics.

### 7.3. Unfinished tasks: 202 Accepted

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-17
Content-Type: application/json
Retry-After: 5

{
  "jobId": "JOB-17",
  "status": "queued",
  "statusUrl": "/v1/report-jobs/JOB-17"
}
```

`202` says the request **was accepted for processing**, yet processing has not finished and might eventually fail. A status body helps consumers learn how to check progress; `Location` and `Retry-After` here are published API conventions. `Retry-After: 5` does not mean the job will definitely finish in 5 seconds.

**Anti-pattern to avoid:** returning `200` with `{"success":true}` simply for queuing a message, making consumers assume business work completed. When choosing `202`, document the state machine, job retention lifetime, terminal error codes, and retry rules.

### 7.4. PUT and PATCH: 200, 201, or 204?

- PUT **creating new** at target URI: `201 Created` when the server actually creates it.
- PUT **replacing an existing resource** successfully: `200` if sending the new state representation or `204` if sending no content.
- PATCH applied successfully: typically `200` with representation or `204` without content, per API contract.
- With **conditional updates** via `If-Match`, if the precondition fails, return `412 Precondition Failed` instead of silently overwriting; error body can follow Problem Details.

PUT/PATCH may also run asynchronously if designed that way; when unfinished, clearly document interim results and tracking instead of prematurely returning commit success.

## 8. Nonexistent, unauthorized, and query errors: pick status before body

Sometimes a JSON response looks “empty” when the underlying cause is completely different.

| Scenario | Status to consider | Body |
| --- | --- | --- |
| Specific resource does not exist | `404 Not Found` | Error info if appropriate. |
| Resource removed and server wants to publish that fact | `410 Gone` | Appropriate info, if policy permits. |
| Data must not be disclosed | `403 Forbidden` or `404` to hide existence | Never expose sensitive info. |
| Missing or invalid authentication | `401 Unauthorized` | Error and suitable `WWW-Authenticate` challenge. |
| Malformed query parameter | `400 Bad Request` or matching error | Safely indicate invalid field. |
| Syntactically valid request unprocessable semantically | `422 Unprocessable Content` when fitting | Business/validation error code. |
| Resource state conflicts with operation | `409 Conflict` | Error code, conflict resolution hints. |
| `If-Match` or other precondition fails | `412 Precondition Failed` | Precondition error if appropriate. |

`404` should not be narrowly understood as “domain does not exist”: it is an HTTP response from a server/gateway. Conversely, if DNS resolution or TLS handshake fails, **there is no HTTP response/status to attach a body to**.

### 8.1. Two similar-looking requests with different contracts

```http
GET /v1/orders?customerId=C-19 HTTP/1.1
Host: api.shop.example
```

If customer C-19 is permitted to query and has no orders yet: `200 OK` with `[]`.

```http
GET /v1/orders/NONEXISTENT-ORD HTTP/1.1
Host: api.shop.example
```

If the order does not exist: `404 Not Found` with error details if any. If a caller attempts to read an order belonging to another tenant, the API may deliberately return `404` to limit information probing. Whether choosing `403` or `404`, the provider must enforce **object-level authorization**, never relying solely on hard-to-guess IDs.

## 9. Structured error bodies: Problem Details per RFC 9457

A good error body is more than `"Something went wrong"`. It should help consumers recognize a stable error type, display an appropriate message, know whether to retry, and correlate with the investigated request.

**Problem Details** is defined by RFC 9457 for HTTP APIs using media type `application/problem+json`. Example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-409-a91

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Cannot cancel order in current state",
  "status": 409,
  "detail": "Order ORD-1042 has already been handed over to the carrier.",
  "instance": "/v1/operations/OP-91",
  "code": "ORDER_STATE_CONFLICT"
}
```

| Field | Meaning | Consumer notes |
| --- | --- | --- |
| `type` | URI identifying the problem type; may link to docs. | Primary type key when committed by API; never rely on `title`. |
| `title` | Short, human-readable summary of the problem type. | May be localized/reworded. |
| `status` | HTTP status for reference inside the body. | **Authoritative** status is the response's HTTP status. |
| `detail` | Specific explanation for this occurrence. | Never parse strings to drive business logic. |
| `instance` | URI identifying the specific error occurrence. | Do not assume it is a fetchable endpoint. |
| `code` | **API-specific extension** in this example. | Can be stable for machine handling if published in contract. |

Standard members are `type`, `title`, `status`, `detail`, and `instance`, all governed by RFC optionality rules; `code` is an **API-chosen extension**, not mandatory per RFC. If `type` is omitted, it defaults to `about:blank`. With `about:blank`, `title` normally matches the standard HTTP reason phrase.

**Important:** a Problem Details body never overrides the HTTP status. If the HTTP response is `500` yet JSON says `"status":400`, that is a bug to investigate; clients must not ignore the HTTP status just because the body disagrees.

### 9.1. Multi-field validation errors

An API can add a custom extension, e.g. `invalidParams`, so clients can render form/input errors:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/invalid-order",
  "title": "Invalid order data",
  "status": 422,
  "code": "ORDER_VALIDATION_FAILED",
  "invalidParams": [
    {"name":"items[0].quantity","reason":"Value must be greater than 0"},
    {"name":"currency","reason":"Unsupported value"}
  ]
}
```

`invalidParams`, `name`, and `reason` here are an **API-defined schema**; RFC 9457 does not mandate these exact names as standard fields. If docs commit to `400` for missing/malformed syntax and `422` for semantic validation, apply that consistently and cover it with tests.

### 9.2. Avoid errors that are both hard to parse and leak data

Never return inside Problem Details:

- Stack traces, SQL queries, or internal table/column names.
- Access tokens, passwords, private keys, secret cookies.
- Details of another tenant's resources or how authorization rules denied access.
- Unnecessary sensitive payload content.
- Language-dependent phrasing used as programmatic keys.

For diagnostics, responses may include a request/correlation ID; server logs retain details under data-protection policies. Bound the length of `detail` and echoed client inputs to prevent unsafe reflection.

## 10. Headers paired with bodies and statuses: never design in isolation

| Header | When to pay attention | Common mistake |
| --- | --- | --- |
| `Content-Type` | JSON/PDF/Problem Details representation is sent. | Sending JSON body with wrong media type, or promising JSON when there is no content. |
| `Location` | `201 Created`, redirects, or job status URI per API convention. | Assuming `Location` on `202` defaults to “already completed”. |
| `ETag` | Validator for caching or concurrent write control when applicable. | Parsing ETag as a business version integer without contract support. |
| `Cache-Control` | Rules for storing and reusing responses. | Caching personal data by mistake, or confusing `no-cache` with `no-store`. |
| `Retry-After` | `429`, `503`, and specific redirect contexts when published. | Assuming the next request is guaranteed to succeed. |
| `WWW-Authenticate` | Challenge on `401 Unauthorized`. | Returning `401` without supplying authentication info per HTTP rules. |
| `Allow` | `405 Method Not Allowed` responses. | Omitting the list of permitted methods. |
| `Content-Encoding` | Body has content coding such as gzip. | Parsing compressed bytes directly as JSON. |
| `Vary` | Response varies by relevant request fields. | Cache serving wrong representation across locales or encodings. |
| `X-Request-ID` or trace context | Tracking requests across gateway/backend. | Treating custom field name as mandatory standard; logging secrets. |

When errors traverse a gateway, the gateway may generate `502`, `503`, or `504` itself **without using the application's JSON schema**. Clients should inspect HTTP status first, check `Content-Type` before parsing any body, and maintain a safe fallback for HTML responses or empty bodies.

### 10.1. Never emit headers contradicting the absence of a body

You cannot “turn `204` into JSON” by adding `Content-Type: application/json` and stuffing `{}` into the body. For statuses forbidding content, **content must not exist**. On HTTP/1.1, sending an illegal body can even cause framing corruption as clients and proxies parse subsequent bytes.

For `HEAD`, headers like `Content-Type` and `Content-Length` describe what the corresponding GET would carry; that never gives HEAD a message body. Interpret semantics by **method + status**, not one header in isolation.

## 11. Choosing among JSON object, array, envelope, and binary

Once you know a body is present, pick the representation based on **outcome type and consumer needs**.

| Representation | When suitable | What must be documented |
| --- | --- | --- |
| JSON object | Single resource or multi-field outcome. | Required/optional fields, types, enums, nullability, units. |
| JSON array | Simple item set needing no extra metadata. | Item schema, meaning of `[]`, ordering, stability. |
| JSON envelope | Collection needing pagination, totals, links, or metadata. | `items`, `page`, `nextCursor`, `total` if present; empty representation. |
| JSON scalar/`null` | Primitive or optional result per contract. | Distinguish resource not found, absent field, and null. |
| `application/problem+json` | HTTP errors needing standardized RFC 9457 structure. | `type`, status, extensions, safe fields. |
| PDF, image, or binary data | Document exports, file downloads, media content. | `Content-Type`, `Content-Disposition`, size, range support if any. |
| No content | Status/method prohibiting or omitting body. | Client must not parse; status/headers carry full meaning. |

For example, an invoice export endpoint can return `200 OK` + `Content-Type: application/pdf` with PDF bytes; the client **must not** invoke a JSON parser merely because other endpoints in the system return JSON.

### 11.1. `null` differs from an absent field

Compare two JSON payloads:

```json
{"customerId":"C-19","phone":null}
```

```json
{"customerId":"C-19"}
```

`phone: null` may mean “explicitly known to have no phone number”, whereas an omitted field may mean “undisclosed/not authorized to read/not supplied”, depending on contract. **You cannot infer these meanings from JSON syntax alone**; document them in schema and docs. For partial updates, a `null` field can also mean deleting a value in media types like JSON Merge Patch.

### 11.2. Never use an empty object to hide missing data

`{}` is valid JSON, yet if the contract requires `id`, `status`, and `total`, returning `200` + `{}` still **violates the schema**. Similarly, `200` + `null` does not automatically replace `404`; if an API intentionally returns nullable results, define it explicitly and verify with consumers.

## 12. Caching, ETag, and 304: when new JSON is not returned

Client reads a product initially:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-01-v4"

{"id":"SKU-01","name":"Programming Book"}
```

Later, client sends:

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-01-v4"
```

If the validator still matches and conditions hold:

```http
HTTP/1.1 304 Not Modified
ETag: "product-01-v4"
Cache-Control: public, max-age=60
```

**`304` has no content**, so the client/cache reuses the stored representation after revalidating and updates metadata per RFC 9111. `304` is neither a business error nor `200` + `[]`.

Cache policies must consider data volatility, permissions, and tenants: public catalogs differ from customer orders or wallets. `Cache-Control: private` and `no-store` have different effects; for sensitive content, state explicitly whether shared caches may store/reuse entries.

**An HTTP status may be cacheable under specific rules, including certain errors like `404`.** Never assume all 4xx/5xx responses are inherently uncacheable. If an error response holds sensitive data or poses stale-data risks, set an appropriate cache policy.

## 13. Clients reading bodies safely: checking method, status, and media type

An HTTP client easily breaks if it calls a JSON parser unconditionally:

```javascript
// Fails on 204, HEAD, 304, empty content, or HTML gateway errors:
const data = await response.json();
```

In JavaScript's `fetch`, HTTP `404` and `500` **normally resolve to a Response object**. Promises reject mainly on network/abort faults; read the HTTP status from `response.status`. Also, `response.ok` is true only for `2xx`, so `304` requires a dedicated branch when conditional GETs are used.

The illustration below focuses on deciding **whether to read a body**:

```javascript
async function requestJson(url, { method = "GET", headers = {}, ...options } = {}) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      method,
      headers: {
        Accept: "application/json, application/problem+json",
        ...headers,
      },
    });
  } catch (cause) {
    // No HTTP response received to inspect status/body.
    throw new Error("No HTTP response received", { cause });
  }

  if (response.status === 304) {
    return {
      kind: "not-modified",
      status: 304,
      etag: response.headers.get("ETag"),
    };
  }

  const noBody =
    method.toUpperCase() === "HEAD" ||
    (response.status >= 100 && response.status < 200) ||
    response.status === 204 ||
    response.status === 205;

  let body = null;
  if (!noBody) {
    const raw = await response.text();
    if (raw.length > 0) {
      const contentType = (response.headers.get("Content-Type") ?? "").toLowerCase();
      const jsonType = contentType.includes("application/json") ||
        contentType.includes("application/problem+json");

      if (jsonType) {
        try {
          body = JSON.parse(raw);
        } catch (cause) {
          throw new Error("Response declared JSON yet body is invalid", { cause });
        }
      } else {
        body = { nonJsonBody: raw.slice(0, 200) }; // Demo fallback; never log secrets.
      }
    }
  }

  if (!response.ok) {
    const code = body && typeof body === "object" ? body.code : undefined;
    throw new Error(`HTTP ${response.status}: ${code ?? "request failed"}`);
  }

  return { kind: "response", status: response.status, body };
}
```

**Limitations of this example:** This is not a production-ready HTTP client. Add timeout/abort policies, response byte limits before buffering into RAM, schema validation, secret protection, handling `application/*+json` media types per contract, binary/streaming support, retries, and real-world edge cases. Specifically, a bodyless `200` only passes syntactically above: **if the contract requires a JSON object, the consumer must still raise a contract-violation error**, rather than quietly treating it as a valid empty result.

### 13.1. Do not let the JSON parser dictate business semantics

Successfully parsing `{"items":[]}` into an object does not prove the system succeeded with real data. The client must also check `response.status`, validate schema, separate `job.status` from HTTP status, and then drive business logic.

### 13.2. Never auto-retry just because the body is empty

Losing a body due to a network fault **differs** from a valid `204 No Content`. When a client times out after an order-creation POST, the server may have committed; blind retries risk duplicates. For side-effecting operations, use provider-supported idempotency keys or transaction IDs for lookup/reconciliation.

## 14. Documenting responses with and without bodies in OpenAPI

The OpenAPI 3.1 snippet below documents key cases for an orders API. This is a **condensed learning spec**, omitting auth schemes, rate limits, and full production details.

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    get:
      summary: List orders visible to caller
      responses:
        "200":
          description: List of orders; may be empty
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: "#/components/schemas/Order"
              examples:
                empty:
                  summary: Empty result set
                  value: []
    post:
      summary: Create order
      responses:
        "201":
          description: Resource created
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
  /orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Read a single order
      responses:
        "200":
          description: Order exists and caller has read permission
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Not found or undisclosed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
    delete:
      summary: Delete order when business rules allow
      responses:
        "204":
          description: Deleted, no response content
        "409":
          description: Order is in a state that cannot be deleted
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
```

Notice `"204"`: the response **omits the `content` field**. That expresses the intent to return no body. `"200"` for the collection declares `array`, so `[]` satisfies the schema. `"404"` specifies `application/problem+json` for an error body. When one status can return multiple media types, declare them and clarify content negotiation.

**Do not rely solely on OpenAPI to verify business behavior.** Test against the real server/gateway to verify statuses, headers, bodies, media types, authorization, and retry effects.

## 15. Compatibility: changing the body can also be a breaking change

Changes that break consumers even when endpoint and HTTP method stay unchanged:

| Change | Risk |
| --- | --- |
| Changing `GET /orders` from `[]` to `204` when empty | Clients parsing JSON arrays fail or behave differently. |
| Changing `GET /orders` from array to `{"items":[]}` | Every consumer expecting a top-level array breaks. |
| Switching `404` to `200` + `null` | Clients/gateways/monitoring mistake errors for success; retry/caching logic breaks. |
| Switching `201` with `Location` to `202` without status URL | Clients lose track of final resource or how to monitor progress. |
| Switching `application/problem+json` error to HTML | JSON parsing fails; often caused by proxy/gateway error overrides. |
| Renaming machine-readable error code `ORDER_NOT_FOUND` | Consumers branching on `code` hit wrong paths. |
| Changing a required object field to `null` | Strict schema clients or numeric math fails. |
| Dropping `ETag`, `Cache-Control`, or `Retry-After` | Alters cache, optimistic concurrency, and retry behavior. |

When evolving a contract, inventory consumers, run contract tests, apply versioning/deprecation policies, and plan migrations. Changing **state evidence** relied on by clients (status, body, metadata) matters just as much as changing endpoints.

## 16. Security, reliability, and performance of response bodies

### 16.1. Security

- Authorization errors never leak details of other tenants' resources, including via `detail`, body length, or predictable timing.
- Responses with private data use suitable cache directives, such as `private` or `no-store` per sensitivity and usage; never use shared caches carelessly.
- Never include tokens, secrets, stack traces, or sensitive payment data in bodies/logs.
- Bound validation error sizes to prevent reflecting oversized or dangerous payloads.
- For `401`, `WWW-Authenticate` carries protocol meaning; `403` is not automatically resolved by retrying with the same credentials.

### 16.2. Reliability

- Clients hitting **network faults without an HTTP response** must handle them separately from a valid `204`.
- With `202`, track jobs to terminal states; never treat every `202` as business success.
- With `429`/`503`, respect `Retry-After`, backoff, and deadlines; for side effects, verify idempotency.
- With `409`/`412`, handle conflicts and fetch fresh state instead of endlessly retrying identical requests.
- Behind gateways, `502`/`504` may differ from service error schemas; provide clean fallbacks and correlation IDs.

### 16.3. Performance

- Large collections need pagination/cursors and page size limits; never return everything just because `200` permits a JSON array.
- Rarely changing data can use `ETag` and conditional GETs to shrink payloads; `304` sends no fresh representation.
- Where appropriate, consider content compression and streaming/binary transfers; clients must honor `Content-Encoding` and `Content-Type`.
- Avoid returning huge bodies on every `201`/PUT if consumers do not need them, yet **never sacrifice contract usability** merely to shave a few bytes.

## 17. Scenario exercises

**Exercise 1 — Empty collection.** Client calls `GET /v1/orders?status=cancelled`. No orders match, yet both collection and parameters are valid. Should the server return `200 []`, `204`, or `404`? Explain.

**Exercise 2 — Nonexistent resource.** `GET /v1/orders/ORD-NOT-FOUND` finds no ID. Why can `200` + `[]` distort meaning? Propose a status and error body.

**Exercise 3 — Resource deletion.** `DELETE /v1/drafts/D-19` succeeds without needing to return the resource. A developer sends `204` followed by `{}` after a blank line. What is wrong?

**Exercise 4 — HTTP status vs. job status.** `GET /v1/report-jobs/JOB-17` returns `200` + `{"status":"failed"}`. Is this an HTTP error? How does the client know the job failed?

**Exercise 5 — Incomplete transaction.** `POST /v1/report-jobs` enqueues work and then returns `200` + `{"success":true}`. What are the risks? Propose an alternative response and way to get the final outcome.

**Exercise 6 — Error body.** An API returns `HTTP 409` with `Content-Type: application/problem+json`, yet the body contains `"status":200` and `"detail"` includes a stack trace/SQL. List the bugs.

**Exercise 7 — Conditional GET.** Client sends `If-None-Match`; server returns `304`. Should the client parse JSON from the `304` body? Where does product data come from?

**Exercise 8 — Changing the contract.** An endpoint previously returned `200 []` for an empty collection. The backend team wants to change it to `204` “to make it lighter”. Why can this be a breaking change even though both HTTP codes denote success?

**Exercise 9 — Parsing decision.** `fetch` receives `204` and `response.json()` throws an error. What should you check before blaming a broken backend?

**Exercise 10 — Diagnostics.** A client receives `504 Gateway Timeout` as HTML instead of the app's Problem Details after `POST /payments`. Can we conclude the payment never executed? How should the client handle it?

<details>
<summary>Suggested answers</summary>

1. Usually `200 OK` + `[]` or an envelope with `items: []`. The collection exists and the query succeeded; an empty result set is valid data, not an error.
2. Use `404 Not Found` per contract, optionally with `application/problem+json` and type/code `ORDER_NOT_FOUND` if disclosure fits permissions. `[]` is easily mistaken for an empty collection.
3. `204` must contain no response content. Never send `{}`; clients must not parse JSON and servers must not emit hidden bodies after headers.
4. No: HTTP GET succeeded in reading the job resource. `status: "failed"` is the business state; the client must inspect this field and handle `failureCode` per contract.
5. `200 success=true` misleads clients into assuming work finished. `202 Accepted` with `jobId`, a status tracking URI, and polling/callback instructions fits acceptance much better.
6. HTTP status `409` conflicts with `"status":200`; the error body leaks sensitive internals; align the status member and replace internals with a stable error code + safe message.
7. No, `304` has no content. The cache/client uses the valid stored representation after revalidation and updates metadata per rules.
8. Clients parsing arrays on every `200` will break with JSON errors on `204`; response structure and control flow change. Assess consumers, docs, and migration plans.
9. Check status first: a valid `204` has no body. `response.json()` failing because there is no JSON to parse is expected; the client needs a no-body branch.
10. No. `504` indicates the gateway did not receive a timely upstream response, yet the backend may have processed the payment. Use idempotency keys or operation/payment IDs to query/reconcile, avoiding blind retries; HTML fallback parsing must never mask the HTTP status.

</details>

## 18. Checklist for API providers and consumers

1. **Separate scenarios:** success with resource, success without content, empty result set, nonexistent resource, validation/permission errors, in-progress tasks.
2. **Pick status before body:** `200`, `201`, `202`, `204`, `304`, `4xx`, `5xx` must accurately reflect HTTP semantics.
3. **Match body to media type:** JSON object, array, envelope, Problem Details, binary, or no content—never mix arbitrarily.
4. **Declare empty outcomes:** is an empty set `[]` or `{"items":[]}`, and how are empty pages vs. missing resources handled?
5. **Respect no-body semantics:** `1xx`, `204`, `205`, `304`, responses to HEAD; never parse or emit illegal bodies.
6. **Purpose-built metadata:** `Content-Type`, `Location`, `ETag`, `Cache-Control`, `Retry-After`, `WWW-Authenticate`, `Allow` where applicable.
7. **Machine-actionable errors:** stable codes/types, non-sensitive detail; separate actual HTTP status from business status.
8. **Network faults vs. HTTP errors:** no response on DNS/TCP/TLS timeouts; for side-effecting requests, verify outcome before retrying.
9. **Documentation/testing:** OpenAPI documents schemas per status; contract tests verify bodies, headers, caching, proxies, and off-happy-path errors.
10. **Evolvability:** changing `[]` to `204`, altering media types, dropping bodies, or renaming error codes must be evaluated as contract changes, not just internal optimizations.

## 19. References and conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, representations, content, `HEAD`, `204`, `205`, `304`, `Location`, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache policies, freshness, validators, and response reuse.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message syntax, status line, header section, and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): conveying HTTP responses via pseudo-headers and frames/streams.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json`, standard members, and extensions.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): documenting responses by status, media type, headers, and schemas.

**Key takeaway:** **`200` + `[]`** is a valid yet empty result set; **`204`** is success with no content; **`404`** reflects an unfound or undisclosed resource; **`202`** signals acceptance for processing; **`4xx/5xx`** describe HTTP failures and may include Problem Details. Choosing response bodies accurately and consistently lets consumers handle outcomes safely, avoid confusing empty data with errors, and avoid wrong retry decisions in real integrations.