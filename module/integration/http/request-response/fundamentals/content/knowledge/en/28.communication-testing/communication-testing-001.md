# Contract Testing of Methods, URLs, Fields, and Content

A client sends `POST /v1/orders` and receives `201 Created`. The test only compares the status with `201` and reports success. After a backend update, the client starts failing: the backend changed `quantity` from an integer to a string, changed `Location` from the order URI to the cart URI, and returned `Content-Type: text/plain` even though the body is still JSON. The status may still be `201`, yet the **communication contract has been broken**.

In the opposite direction, a test asserts that the HTTP response must contain `Connection: keep-alive`. That test fails when the frontend switches to HTTP/2, where this HTTP/1.1 connection field is **invalid**. It turned a transport-layer detail into a business requirement.

**HTTP API contract testing** verifies that consumer and provider agree on **methods, URIs (scheme/authority/path/query), request/response fields, bodies, statuses, and related rules**. A contract must distinguish what is **required** from what is **optional**, how invalid input is handled, and compatibility as the system evolves.

This lesson belongs to the **Communication Testing** chapter, **HTTP request–response fundamentals** module. We will connect URL components, methods, status codes, headers, and bodies with **caching, redirects, content negotiation, HTTP versions, and transport errors** to catch breaking changes before clients fail in production. The hostname `api.example.test`, accounts, and IDs below are illustrative only; test only endpoints you own or have permission to test.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Express a contract as distinct assertions for **method, URL, query, headers, body, and response**.
2. Distinguish provider tests, consumer-driven contract tests, integration tests, and end-to-end tests.
3. Test safe/idempotent semantics of `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, and `DELETE`.
4. Verify scheme/authority/path/query, URL encoding, repeated queries, default values, and path routing.
5. Verify `Content-Type`, `Accept`, `Accept-Language`, `Accept-Encoding`, authorization, and HTTP validators.
6. Describe requests/responses using OpenAPI 3.1/JSON Schema, including required fields, types, ranges, enums, nulls, and nested objects.
7. Verify **status + headers + response representation + domain invariants** as a cohesive combination.
8. Distinguish `4xx`/`5xx` HTTP responses from DNS/TLS/connect/timeout/reset failures lacking an HTTP response.
9. Write positive/negative/boundary/compatibility/security-focused cases without hardcoding random data.
10. Use `curl`, Java 17 `HttpClient`, JUnit 5, and Spring MockMvc within their proper scopes.
11. Test cache revalidation, redirects, conditional requests, and idempotency on retries.
12. Set up consumer/provider verification and compatibility gates in CI.

## 2. What Components Make Up an HTTP Contract?

```mermaid
flowchart TB
    C["Consumer: browser/mobile/service"] -->|"HTTP request"| P["Provider: gateway/origin"]
    P -->|"HTTP response"| C
    Q["Request contract"] --> M["Method + target URI"]
    Q --> H["Request fields + body"]
    R["Response contract"] --> S["Status + response fields"]
    R --> B["Representation body/error model"]
    C --- Q
    P --- R
    X["Cross-cutting: auth, cache, redirect, retry, versioning"] --> Q
    X --> R
```

| Component | Example | What to verify |
| --- | --- | --- |
| Method | `GET`, `POST` | Allowed? What are its effects/idempotency? |
| Scheme | `https` | Does TLS/trust policy match? |
| Authority | `api.example.test:443` | Right origin/virtual host? |
| Path | `/v1/products/42` | Route/ID/type/canonicalization? |
| Query | `?locale=vi&page=2` | Defaults, ranges, order, duplicates? |
| Request fields | `Accept`, `Content-Type`, `Authorization` | Required/allowed/value syntax? |
| Request body | `productId`, `quantity` | JSON syntax/schema/business validation? |
| Status | `200`, `201`, `404`, `409` | Matches each outcome? |
| Response fields | `Content-Type`, `Location`, `ETag` | Present and matching proper semantics? |
| Response content | JSON product/order/error | Schema, content, invariants? |
| Cache | `Cache-Control`, `Vary`, `304` | Freshness/revalidation/variants? |
| Redirect | `3xx` + `Location` | New URI, method/credential scope? |
| Failure | Reset/timeout vs `4xx`/`5xx` | Was there a real HTTP response? |
| Evolution | `/v1`, optional fields | Do older consumers still work? |

A contract covers only published/agreed commitments, **not every incidental detail**. For example, JSON object property order, ephemeral ports, internal trace IDs, or `Date` timestamps exact to the second should normally not be asserted against a hardcoded value.

## 3. Sample API Contract Used Throughout This Lesson

We agree on an **illustrative** e-commerce API, not a mandatory standard for every system:

- `GET /v1/products/{id}`: retrieve product, with `ETag` and cache metadata.
- `HEAD /v1/products/{id}`: retrieve metadata, no response content.
- `POST /v1/orders`: create order, return `201`/`Location`, support `Idempotency-Key`.
- `GET /v1/orders/{id}`: retrieve order with proper authorization.
- `DELETE /v1/orders/{id}`: cancel if business state allows.

### 3.1. GET Product

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=60
ETag: "p42-v3"
Vary: Accept-Language

{"id":42,"name":"Bút bi","priceMinor":15000,"currency":"VND","available":true}
```

Example contract: `id` positive integer, `name` non-empty string, `priceMinor` non-negative integer, `currency` provider-supported currency code, `available` boolean. `locale` is optional; the precedence policy between `locale` and `Accept-Language` must be stated explicitly. In this sample, `locale` may override language selection per policy, while `Vary: Accept-Language` is used when the representation depends on that request field.

### 3.2. POST Create Order

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-demo-001

{"productId":42,"quantity":2}
```

Response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/9001
Content-Type: application/json
Cache-Control: no-store

{"id":9001,"productId":42,"quantity":2,"status":"CREATED"}
```

Sample contract:

- Request body has positive integer `productId`, integer `quantity` from 1 to 99.
- `Content-Type: application/json` is required.
- `201` and `Location` reference the created order.
- `Idempotency-Key` is meaningful **because this API publishes and implements** deduplication within a defined scope/time window; HTTP does not provide exactly-once delivery from the header alone.
- Response contains no secrets or PII outside the contract.
- When validation fails, the provider returns the published error status/model; it must not silently return `500` for input errors.

### 3.3. Endpoint Table

| Method + URI | Success | Key negative cases |
| --- | --- | --- |
| `GET /v1/products/{id}` | `200` + JSON/ETag | Invalid ID, `404`, `406` |
| `HEAD /v1/products/{id}` | `200` + metadata, no body | `404`, content rules |
| `POST /v1/orders` | `201` + `Location` + body | `400` syntax, `415` media type, `422` validation, `409` conflict |
| `GET /v1/orders/{id}` | `200` + private order | `401`/`403`/`404` per security policy |
| `DELETE /v1/orders/{id}` | `204` if canceled per contract | `404`, `409`, authorization |
| `PUT /v1/orders` disallowed | `405` + `Allow` | Must not turn into `500` |

`400`, `422`, `409`, etc. are **specific choices of the sample contract** when describing each scenario; do not assume every API must return the exact same code for the same type of business validation.

## 4. How Do Contract Tests Differ from Unit, Integration, and E2E Tests?

| Type | Verifies | Does not guarantee |
| --- | --- | --- |
| Unit test | Functions/validators/controllers/mappers | HTTP serialization/proxies/network |
| Provider contract test | Provider runtime satisfies method/URL/status/schema | Every private assumption of all consumers |
| Consumer-driven contract | Interactions a consumer relies on and provider verifies | Full business workflows or load |
| Integration test | HTTP server + filters + DB/external dependencies working together | All end-user journeys |
| End-to-end | Journeys across real systems | Fast debugging, stability at large scale |
| OpenAPI lint/schema validation | Documentation/spec is structurally valid | Runtime compliance |
| Security/robustness test | Auth/invalid/malformed/boundary traffic | Full replacement for HTTP semantics tests |

```mermaid
flowchart LR
    S["OpenAPI/JSON Schema"] --> C["Consumer-side tests/stub"]
    S --> P["Provider-side verification"]
    C --> CI["CI compatibility gate"]
    P --> CI
    CI --> D["Deploy/monitor/canary"]
```

### 4.1. Mock Passes Yet Provider Is Wrong

Consumer stub returns `{"quantity":2}`, while the real provider runtime returns `{"quantity":"2"}`. Consumer stub-only tests pass; provider conformance tests must catch the bug. **A mock is not proof that the real provider is compatible**.

### 4.2. Consumer-Driven Contracts Must Not Lock Down Every Field

A consumer needs only `id` and `status`; it can accept the provider adding an optional `shippingEstimate`. A contract test should not arbitrarily forbid new fields if the policy is a **tolerant response reader**. Conversely, request inputs can be strict to catch typos.

## 5. HTTP Methods: Right Action and Semantics

| Method | Safe | Idempotent | Key things to test |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | No intentional business mutation, status/cache |
| `HEAD` | Yes | Yes | Metadata matching GET, **no response content** |
| `OPTIONS` | Yes | Yes | Capabilities/`Allow`/CORS per policy |
| `POST` | Not by default | Not by default | Create/process, idempotency if supported |
| `PUT` | No | Yes | Repeating same representation has same intended effect |
| `DELETE` | No | Yes | Second call may return a different status |
| `PATCH` | Not by default | Not by default | Patch format, preconditions, conflicts |
| `CONNECT` | Tunnel | Per tunnel contract | Do not test like ordinary GET |

**Safe** does not mean no access logs/metrics are written; it means the method does not request a state-changing effect. **Idempotent** means the intended state effect does not change on repetition, not that the status codes of two calls must be equal.

### 5.1. GET Must Not Create Orders

```http
GET /v1/orders/create?productId=42&quantity=2 HTTP/1.1
Host: api.example.test

```

If this endpoint creates an order, crawlers, browser prefetching, or retries can trigger side effects. Contract tests must check **business state before and after**, not just `200`.

### 5.2. Method Not Allowed: 405 + Allow

```http
PUT /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":2}
```

Provider may return:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, POST
Content-Type: application/problem+json

{"type":"about:blank","title":"Method Not Allowed","status":405}
```

**`405` must include an `Allow` field** listing methods permitted on the target resource per semantics. `501 Not Implemented` differs from `405`: 501 concerns a method the server is generally unable to support, whereas 405 means the method is disallowed for that resource.

### 5.3. HEAD Contains No Response Body

- Status and relevant metadata may correspond to GET under identical circumstances.
- `HEAD` has no response content, even though `Content-Length` may indicate the content length of an equivalent GET per rules.
- Do not assert the body must be `"{}"`.
- Certain content-related fields may differ or be omitted per HTTP rules.

### 5.4. Idempotency Does Not Mean Identical Responses

A `PUT` creating a resource the first time may return `201`, and `200`/`204` on subsequent calls; the intended final resource state remains idempotent. Tests should verify **final state** and preconditions rather than merely snapshotting status.

## 6. URLs: Scheme, Authority, Path, Query, and Encoding

```text
https://api.example.test:8443/v1/products/42?locale=vi&page=2

scheme:   https
host:     api.example.test
port:     8443
path:     /v1/products/42
query:    locale=vi&page=2
fragment: none
```

A URI fragment `#section` is not part of the request-target transmitted in an HTTP request.

### 6.1. Path Variables and Routing

| Path | Sample contract |
| --- | --- |
| `/v1/products/42` | `200` if fixture exists |
| `/v1/products/999999` | `404` if nonexistent |
| `/v1/products/abc` | `400` if contract rejects wrong ID type |
| `/v1/products/0` | `400`/`404` per published policy |
| `/v1/products/-1` | Validation per contract |
| `/v1/products/42/` | Redirect, alias, or 404? Must be defined |
| `/V1/products/42` | Do not assume paths are case-insensitive |
| `/v1/products/42?unknown=x` | Unknown-param policy |

HTTP does not mandate that every malformed ID return `400`; follow the agreed policy consistently.

### 6.2. Percent-Encoding and Normalization

Test paths with:

- Unicode and Vietnamese diacritics in path segments.
- Reserved `/`, `?`, `#` when used as data needing escaping.
- Encoded slash `%2F`, encoded percent `%25`, double encoding.
- Invalid percent escape `%GZ`.
- Dot segments `.`, `..`, duplicate slashes, trailing slashes.
- Normalization across gateways/proxies and origin.

Note that URI encoding operates on **bytes + percent-encoding**; do not use string replacement as a parser. Mismatches between proxies and origins can cause routing/security bugs. Only test edge-case payloads in labs/authorized endpoints.

### 6.3. Query Parameters

```text
GET /v1/products?category=pen&page=2&pageSize=20
GET /v1/products?tag=a&tag=b
GET /v1/products?tag=
GET /v1/products
```

Define required/optional parameters, defaults, min/max, repeated parameter policy, unknown keys, whether `tag=` differs from absent, case sensitivity, query order significance, and how `+`/`%20` are decoded in form-style queries. Do not assume queries are always a one-key-one-value dictionary.

### 6.4. API Version Is Not HTTP Version

`/v1` is an API version in the path. It can run over HTTP/1.1, HTTP/2, or HTTP/3. Business contract tests must not hardcode negotiated ALPN unless the API commits to a specific transport version.

## 7. HTTP Request Fields: Names and Values Differ

HTTP field names are semantically case-insensitive; H2/H3 require lowercase field names on encoding. **Do not test raw wire field-name casing as an end-to-end contract.**

| Field | What to check | Common mistake |
| --- | --- | --- |
| `Host` / `:authority` | Accurate target origin | Routing confusion/spoofing |
| `Accept` | Acceptable media types | Confusing with request Content-Type |
| `Content-Type` | Type of actual content | Demanding JSON when server returns other bytes |
| `Accept-Language` | Client language preference | Thinking server must strictly return that language |
| `Content-Language` | Representation language | Mismatched variant |
| `Accept-Encoding` | Compressions client accepts | Allowing gzip ≠ requiring gzip |
| `Content-Encoding` | Actual representation compression | Confusing with Transfer-Encoding |
| `Authorization` | Token/scheme/scope | Logging secrets, unauthorized forwarding |
| `Idempotency-Key` | Scope/replay handling if API supports | Assuming header alone ensures exactly-once |
| `If-Match`/`If-None-Match` | HTTP preconditions/validators | Broken conditional semantics |
| `Cache-Control`/`Vary` | Caching and variants | Treating cache freshness as socket TTL |
| `Location` | New resource/redirect | Validating by status alone |
| `Retry-After` | Response delay hint | Parsing only integers, ignoring HTTP-date |
| `Set-Cookie` | Cookie attributes/scope | Merging wrongly with commas |
| `Origin` | Browser CORS context | Treating CORS as authentication |
| `traceparent` | Request correlation | Treating trace ID as identity |

### 7.1. Content-Type vs Accept

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"productId":42,"quantity":2}
```

`Content-Type` states what content **is being sent**; `Accept` states what representation **is desired in return**. Unsupported request media types can trigger `415`. When no acceptable representation can be produced and the provider chooses rejection, `406` is appropriate.

### 7.2. Duplicate/Invalid Headers Need Negative Tests

Test conflicting duplicate `Content-Length`, anomalous `Host`/`Authorization`, mixed casing, invalid characters, CR/LF injection, and list-valued fields per HTTP parsing rules. Do not merge `Set-Cookie` arbitrarily; do not pass `Connection`/`Keep-Alive`/`Transfer-Encoding` verbatim over H2/H3.

## 8. Content Negotiation: Media Type, Language, Coding

| Request | Expectation if sample contract applies |
| --- | --- |
| `Accept: application/json` | `200` + JSON content type |
| `Accept: application/xml` | `406` if JSON-only and provider chooses rejection |
| `Accept: */*` | Likely JSON per default |
| `Accept-Language: vi` | `Content-Language: vi` and Vietnamese name |
| `Accept-Language: en` | English variant if API supports |
| `Accept-Encoding: gzip` | May be gzip; not mandatory |
| `Content-Type: text/plain` on JSON POST | `415` |
| `Content-Type: application/json` with invalid JSON syntax | `400` per contract |

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=1, application/*;q=0.8
Accept-Language: vi;q=1, en;q=0.6
Accept-Encoding: gzip, identity;q=0.5

```

Check `q` values, wildcards, defaults, fallbacks, `Vary`, and content codings. `gzip`/`br` compress the representation body, differing from HPACK/QPACK in H2/H3. **Never assert that sending `Accept-Encoding: gzip` forces the response to carry `Content-Encoding: gzip`.**

## 9. JSON Contract: Missing, Null, Empty, Types, and Precision

The following three objects are different:

```json
{"productId":42,"quantity":2}
```

```json
{"productId":42,"quantity":null}
```

```json
{"productId":42}
```

If `quantity` is a required integer, only the first case is valid. `"2"` (string) differs from `2` (number); if a mapper coerces types automatically, decide in the contract whether that is permitted.

| Group | Cases |
| --- | --- |
| Presence | Missing/null/empty string |
| Types | Integer, decimal, string, boolean, object, array |
| Range | 0/1/99/100, negative, large overflow |
| String | Whitespace, Unicode, max length, control chars |
| Enum | Supported/unknown/mixed case |
| Arrays | Empty, max count, duplicates, nested errors |
| Dates | ISO 8601, UTC/offset, invalid and timezone boundaries |
| Body | Empty, truncated, oversized, wrong Content-Length |

### 9.1. JSON Object Property Order Is Not a Contract

```json
{"productId":42,"quantity":2}
```

```json
{"quantity":2,"productId":42}
```

Do not compare raw JSON strings and fail just because key order or whitespace differs; **parse JSON and validate types/values/invariants**. Array order can be significant if defined by the API.

### 9.2. Content-Encoding and Length

With `Content-Encoding: gzip`, the body on the wire is compressed bytes. Libraries may decode it before the application sees the JSON string. `Content-Length`, if sent, reflects the byte count matching the encoded content per HTTP semantics, not simply `JavaString.length()` after decompression.

## 10. JSON Schema: Turning Expectations into Rules

Schema **Draft 2020-12** for the order-creation request:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/order-create-request",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": ["productId", "quantity"],
  "properties": {
    "productId": {"type": "integer", "minimum": 1},
    "quantity": {"type": "integer", "minimum": 1, "maximum": 99}
  },
  "additionalProperties": false
}
```

- `required` catches missing fields.
- `type` catches type mismatches.
- `minimum`/`maximum` catches boundary violations.
- `additionalProperties: false` is a **strict request choice** to catch typos; not mandatory for every API.
- For **responses**, policy may allow extra optional fields to preserve forward compatibility.

JSON Schema **cannot** verify HTTP status, `Location`, auth, body completeness, or duplicate order creation unless paired with exchange/business assertions.

## 11. Status + Fields + Body Must Agree

```mermaid
flowchart TD
    R["HTTP response"] --> S["Status valid for scenario"]
    R --> H["Headers/fields match semantics"]
    R --> B["Body schema and business invariants"]
    S --> P["Pass only when all required constraints hold"]
    H --> P
    B --> P
```

| Status | How to verify |
| --- | --- |
| `200 OK` | Response schema/content/metadata accurate |
| `201 Created` | Resource created, `Location`/response per contract |
| `202 Accepted` | Async operation, polling/status contract |
| `204 No Content` | **No response content** |
| `206 Partial Content` | Range/`Content-Range`/body accurate |
| `304 Not Modified` | **No response content**, validator/cache rules |
| `400 Bad Request` | Syntax/parameter error per contract |
| `401 Unauthorized` | Authentication challenge; `WWW-Authenticate` when appropriate |
| `403 Forbidden` | Authenticated yet unauthorized |
| `404 Not Found` | Resource absent or concealed per policy |
| `405 Method Not Allowed` | `Allow` reflects permitted methods |
| `406 Not Acceptable` | Negotiation could not pick suitable representation |
| `409 Conflict` | Resource state conflict |
| `412 Precondition Failed` | ETag/conditional write failed |
| `413 Content Too Large` | Payload size rule |
| `415 Unsupported Media Type` | Unsupported request content type |
| `422 Unprocessable Content` | Semantically invalid content per API design |
| `429 Too Many Requests` | Rate policy, `Retry-After` if API uses it |
| `500/502/503/504` | Server/gateway failures; distinguish status and origin |

Whether validation uses `400` or `422` is a **contract-specific** decision; never impose a rigid universal rule across all providers.

### 11.1. Problem Details Error Representation

`application/problem+json` per RFC 9457 may be used:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "quantity must be between 1 and 99",
  "instance": "/v1/orders"
}
```

Test that the real HTTP status and body `status` are consistent; validate `type`/`title`/`detail`/`instance` per semantics. `detail` may be localized, so prefer stable `type`/application error codes rather than exact English wording unless immutability is published. Never leak stack traces, SQL, or tokens.

## 12. Negative Tests Require State Isolation

| Case | Expectation |
| --- | --- |
| Unsupported method | `405` + `Allow` |
| Invalid path ID | `400`/`404` per API |
| Query pageSize=0 or over max | Validation failure |
| Request `Content-Type: text/plain` | `415` |
| `Accept: application/xml` when JSON-only | `406` if rejecting negotiation |
| Broken JSON syntax | `400` + no commit |
| Missing required property | Validation failure + no commit |
| `quantity=0`/`100` | Boundary failure |
| `quantity="2"` | Type error if strict |
| Unauthorized user | `401`/`403` per case |
| Stale `If-Match` | `412`, no overwrite |
| Oversized body | `413` if triggered |
| Unknown JSON key | Reject/ignore per policy |
| Duplicate idempotency key | One logical operation per policy |

Never use production data to test POST/DELETE, and never run fuzzing or rate-limit storms on unauthorized systems. Seed/cleanup fixtures or use isolated test tenants.

## 13. Boundary Values and Invariants

For `quantity∈[1,99]`, test:

```text
valid boundaries:      1, 99
near-invalid:          0, 100
typical:               2, 50
type-invalid:          "2", 2.5, null, [], {}
overflow candidates:   numbers exceeding parser/schema limits
```

Test invariants rather than random snapshots:

- Order ID positive, not forced to equal 9001.
- `productId` and `quantity` in response match request.
- `status` is in the API's allowed enum.
- `Location` points to the right resource; re-query if committed in contract.
- No two orders created for the same idempotency key within the provider's supported scope.
- If a list endpoint publishes sorting, check tie-breakers and stable pagination.
- Do not assert JSON object key order.

## 14. Fixtures and Test Environment

```text
Given:
  Product P exists and is available.
  Product Q does not exist.
  User A has permission to create orders.
  User B has no permission to read A's orders.
  Database/test state is reset before scenario.

When:
  POST /v1/orders with valid JSON.

Then:
  HTTP 201, Location, response schema,
  one logical operation for the published idempotency key.
```

- Do not assume illustrative product IDs exist in real environments.
- To test origin handlers, prevent CDN caching from masking requests.
- To test caching, run dedicated HIT/MISS/revalidation cases.
- MockMvc verifies controllers/filters/serialization at the test tier; it **does not replace** TLS/gateway/CDN tests.
- All tests need reproducible data, deterministic clocks or timestamp tolerances, isolation, and cleanup.

## 15. OpenAPI 3.1: Describing Contracts at the HTTP Exchange Level

**OpenAPI** centralizes operation paths/methods, parameters, request bodies, response statuses, headers, and schemas. An **OpenAPI 3.1** excerpt for the sample orders contract:

```yaml
openapi: 3.1.0
info:
  title: Orders API (illustrative)
  version: 1.0.0
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create order
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Order created
          headers:
            Location:
              required: true
              description: URI referencing the new order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Invalid JSON syntax
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "415":
          description: Unsupported request media type
        "422":
          description: Invalid order data
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [productId, quantity]
      properties:
        productId:
          type: integer
          minimum: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 99
      additionalProperties: false
    Order:
      type: object
      required: [id, productId, quantity, status]
      properties:
        id:
          type: integer
          minimum: 1
        productId:
          type: integer
          minimum: 1
        quantity:
          type: integer
          minimum: 1
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELED]
    Problem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
```

### 15.1. OpenAPI Does Not Automatically Guarantee Runtime Correctness

A valid spec file can still coexist with an implementation returning `quantity` as a string. Testing must:

1. Lint/validate OpenAPI syntax and references.
2. Generate test cases exercising HTTP operations.
3. Call the **provider runtime** or test harness.
4. Validate HTTP statuses, headers, schemas, and domain invariants.
5. Cross-check interactions consumers actually use.
6. Gate breaking changes in CI.

### 15.2. Distinguishing Request Schemas from Response Schemas

In the example, `CreateOrderRequest` is strict with `additionalProperties: false` to catch typos. `Order` does not forbid unknown properties, allowing consumers to receive additional optional response fields under a forward-compatible policy.

If an API wants `Idempotency-Key` optional, update both spec and tests; in the example **required** is an illustrative choice. Header `minLength`/`maxLength` constraints do not define full replay/expiry semantics; those rules require documentation and integration tests.

### 15.3. Do Not Turn Examples into "Static Snapshot Tests"

`Location` may contain a dynamically generated ID. Tests should parse the URI, verify valid path/authority, and re-query the resource per contract, rather than asserting `/v1/orders/9001` every time.

## 16. Designing a Scenario Matrix Before Writing Code

A solid test suite follows **preconditions → request → expected status/fields/body → side effects → cleanup**:

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Product exists | Valid ID seeded | GET + Accept JSON | `200`, schema, ETag |
| Product absent | Unseeded ID | GET | `404`, error model |
| Invalid path ID | Unparseable path | GET | `400`/`404` per contract |
| Unacceptable representation | XML only | GET | `406` if API chooses rejection |
| Create order | Valid product | POST JSON + new key | `201`, Location, matching record |
| Create with bad JSON | State unchanged | POST invalid JSON | `400`, no new order |
| Quantity out of range | State unchanged | POST quantity=0 | Sample `422`, no order |
| Wrong media type | State unchanged | POST text/plain | `415` |
| Duplicate key | Order already created | POST same key/payload | No extra order within scope |
| Key reuse different payload | Key already used | POST different payload | Conflict/error per idempotency policy |
| Unauthorized | User B does not own order | GET/DELETE A's order | `403`/`404` per security policy |
| Stale ETag | Resource updated | If-Match old ETag | `412`, no mutation |
| Revalidation | Representation unchanged | If-None-Match current | `304`, no body |
| Unsupported method | Route present | PUT on POST-only route | `405` + `Allow` |

### 16.1. Every Test Must Know Which Layer It Measures

- Unit validator tests measure schema/range logic.
- HTTP handler/provider tests measure request mapping and serialization.
- Gateway tests measure routing and header normalization.
- Consumer contract tests measure assumptions in the SDK/client.
- Real-network tests measure TLS/ALPN/transport and timeouts.

A **contract-test pass** in MockMvc does not prove CDN cache keys or HTTP/3 QPACK work; assign clear responsibilities to each test.

## 17. Practicing curl: Reading Requests and Responses as a Contract

### 17.1. Testing HTTP GET with Headers

```bash
curl --silent --show-error --include \
  --header 'Accept: application/json' \
  --header 'Accept-Language: vi' \
  'https://api.example.test/v1/products/42?locale=vi'
```

Verify: HTTP status, `Content-Type`, `Content-Language`, JSON schema, `Cache-Control`, `ETag`. `--include` prints response headers; the terminal is not a schema validator.

### 17.2. Printing Status and Actual HTTP Version Explicitly

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'http_status=%{http_code} http_version=%{http_version}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

`%{http_version}` is the protocol **curl actually used on the transfer hop**. `--http2` may not achieve H2 if negotiation lacks support; do not treat the flag as proof of H2. API `/v1` in the path is not HTTP/1.1 protocol.

### 17.3. Sending JSON POST and Reading Location

```bash
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --header 'Idempotency-Key: create-order-demo-002' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'
```

Verifications:

1. Status `201` matches.
2. Response `Location` is present and points to the right resource (per contract).
3. Response `Content-Type` matches JSON.
4. Body parses cleanly, `id` is a positive integer, `quantity=2`, `productId=42`.
5. No duplicate order is created when repeating the key per policy.
6. Do not hardcode order ID if the runtime generates IDs dynamically.

### 17.4. Testing Media Type and JSON Syntax Errors

```bash
# Send JSON-looking body while declaring text/plain.
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: text/plain' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'

# JSON Content-Type yet syntactically invalid JSON payload.
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"productId":42,"quantity":' \
  'https://api.example.test/v1/orders'
```

In the sample contract, expectations are `415` and `400` respectively; other providers may classify differently. When security requirements apply, missing Authorization may block the request **before** parsing; configure valid credentials when testing validation.

### 17.5. Testing 405/Allow

```bash
curl --silent --show-error --include \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'
```

If `405` is returned, verify `Allow`. However, a reverse proxy/auth layer may intercept before routing; design tests with appropriate environments/authorization to observe the provider's actual method handling.

### 17.6. curl Exit Code Differs from HTTP Status

By default, `curl` can exit with code **0 even when the HTTP response is `404`/`422`**, because the transfer succeeded at the transport level. The `--fail-with-body` option (where supported by the build) treats statuses 400 and above as failures in curl exit semantics while keeping the response body.

Never write automation relying solely on shell exit codes while ignoring HTTP status. And a DNS/TLS/connect failure may yield no HTTP status at all.

### 17.7. Avoid Logging Sensitive Information

`--verbose`/`--trace` can expose `Authorization`, cookies, query tokens, and PII. Test only authorized endpoints and redact logs before sharing.

## 18. Writing a Small Shell Smoke Test Without Confusing Statuses

A POSIX shell example for a read-only endpoint with a ready fixture (do not run against production without permission):

```bash
#!/bin/sh
set -eu

URL='https://api.example.test/v1/products/42'

# curl returns HTTP status; save body to a temp file scoped to the test script.
BODY_FILE="$(mktemp)"
trap 'rm -f "$BODY_FILE"' EXIT HUP INT TERM

STATUS="$(curl --silent --show-error \
  --output "$BODY_FILE" \
  --write-out '%{http_code}' \
  --header 'Accept: application/json' \
  "$URL")"

if [ "$STATUS" != '200' ]; then
  echo "FAIL: expected 200, actual=$STATUS" >&2
  exit 1
fi

# This is only an HTTP status smoke test; JSON/schema must be validated separately.
echo "PASS: GET 200"
```

**Limitations:** this script does not prove the body is valid or `Content-Type` is right. Add schema validators/language-appropriate HTTP tests for **full contract verification**. Do not use temp files to store PII responses without protection policies.

## 19. Java 17 HttpClient: Verifying Method, URI, Status, and Headers

JDK 17 includes `java.net.http.HttpClient` for HTTP/1.1 or HTTP/2. It does not include HTTP/3 in the standard JDK 17 API.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class HttpContractSmokeDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> res = client.send(
            req,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (res.statusCode() != 200) {
            throw new AssertionError(
                "Expected 200; actual=" + res.statusCode());
        }

        String contentType = res.headers()
            .firstValue("Content-Type")
            .orElseThrow(() -> new AssertionError(
                "Missing Content-Type"));

        if (!contentType.toLowerCase(java.util.Locale.ROOT)
                .startsWith("application/json")) {
            throw new AssertionError(
                "Unexpected Content-Type: " + contentType);
        }

        if (res.headers().firstValue("ETag").isEmpty()) {
            throw new AssertionError("Missing ETag");
        }

        System.out.println("HTTP version used: " + res.version());
        System.out.println("Status, Content-Type and ETag: PASS");
    }
}
```

### 19.1. What Does This Java Code Verify?

- The HTTP client sent a GET to the constructed URI.
- The response has `200`, a compatible `Content-Type` prefix, and `ETag` per the sample contract.
- `res.version()` reports the **actual transfer version**, not the API version.
- `3xx` redirects will not auto-follow thanks to `Redirect.NEVER`.
- A JSON parser/schema validator must still be added to actually check `id`, `priceMinor`, `name`, and `available`.

### 19.2. Do Not Parse JSON with contains/regex

Weak approach:

```java
// Insufficient for contract checking:
boolean looksOkay = res.body().contains("\"quantity\":2");
```

This depends on serialization whitespace/ordering, can falsely match inside nested text, and does not verify JSON syntax. Use Jackson, JSON-B, or a compatible JSON Schema validator to parse into a tree/model, then assert types and values.

### 19.3. Limitations of BodyHandlers.ofString

Use `ofString()` for small bodies. For large/streaming responses, use appropriate handlers, limit bytes, and **read/close bodies properly**; receiving HTTP status headers does not prove the full body arrived.

## 20. Java + Jackson: Checking Schemas with Typed Assertions

Example with **Jackson Databind** (external dependency beyond JDK: `com.fasterxml.jackson.core:jackson-databind`, version matching your environment):

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class ProductJsonContract {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void assertProductJson(String json) throws Exception {
        JsonNode root = MAPPER.readTree(json);

        if (!root.isObject()) {
            throw new AssertionError("Expected JSON object");
        }
        if (!root.path("id").isIntegralNumber()
                || root.path("id").longValue() < 1) {
            throw new AssertionError("id must be positive integer");
        }
        if (!root.path("name").isTextual()
                || root.path("name").textValue().isBlank()) {
            throw new AssertionError("name must be nonempty string");
        }
        if (!root.path("priceMinor").isIntegralNumber()
                || root.path("priceMinor").longValue() < 0) {
            throw new AssertionError("priceMinor must be nonnegative");
        }
        if (!root.path("currency").isTextual()) {
            throw new AssertionError("currency must be a string");
        }
        if (!root.path("available").isBoolean()) {
            throw new AssertionError("available must be boolean");
        }
    }
}
```

This code is **part of a conformance test**, not a full replacement for JSON Schema: it does not yet check currency enums, unknown field policies, numeric overflows beyond Java long, or media types. Use a validator compatible with the chosen JSON Schema draft to enforce full schemas.

## 21. Spring Boot: Testing the Provider via MockMvc

A minimal Spring MVC example with validation. To run, you need **Spring Web**, **Bean Validation**, and **Spring Test/JUnit 5** dependencies compatible with your framework version:

```java
package example.contract;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;

@RestController
@RequestMapping("/v1/orders")
public class OrdersController {
    public record CreateOrder(
        @Min(1) long productId,
        @Min(1) @Max(99) int quantity
    ) {}

    public record Order(
        long id,
        long productId,
        int quantity,
        String status
    ) {}

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<Order> create(
            @Valid @RequestBody CreateOrder input) {

        // Demo: fixed ID solely for illustration, not production.
        Order order = new Order(
            9001L,
            input.productId(),
            input.quantity(),
            "CREATED"
        );

        return ResponseEntity
            .created(URI.create("/v1/orders/" + order.id()))
            .body(order);
    }
}
```

With this controller:

- `@PostMapping` selects method/path/consumes/produces.
- `@Valid` requires validation infrastructure.
- `@Min`/`@Max` check ranges, yet primitive `long/int` do not cleanly distinguish missing vs zero vs null; production APIs should use boxed types with `@NotNull` or suitable input models.
- The demo **does not implement idempotency**, authorization, persistence, or the sample contract's error envelope.
- Therefore, mark test scopes clearly as **controller-only** and do not claim the full order contract is implemented.

### 21.1. MockMvc Testing Method/Status/Location/JSON

```java
package example.contract;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrdersControllerContractTest {
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrdersController())
        .build();

    @Test
    void createReturns201LocationAndBody() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42,\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/v1/orders/9001"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value(9001))
            .andExpect(jsonPath("$.productId").value(42))
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.status").value("CREATED"));
    }

    @Test
    void wrongMediaTypeIsRejected() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .content("not-json"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void unsupportedMethodIsRejected() throws Exception {
        mvc.perform(put("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists("Allow"));
    }
}
```

### 21.2. Limitations That Must Be Disclosed

- `standaloneSetup` tests **controller/mapping/serialization within the configured scope**, without running all production filters, security, or exception handlers.
- `jsonPath` typically requires JSONPath dependencies provided by Spring Test in the project; verify versions/dependencies.
- The `405`/`Allow` test relies on HTTP/Spring handler mapping, though controller advice, security filters, or proxies can alter responses.
- The controller snippet does not implement duplicate-idempotency-key behavior; **do not write passing tests for unimplemented behavior**.
- To test real error models/validation, add `ControllerAdvice`, validators, and `@WebMvcTest`/`@SpringBootTest` as appropriate.
- Never treat MockMvc as testing ALPN, TCP keep-alive, or actual HTTP/2/H3 wire protocols.

## 22. Consumer Contract Tests: What Clients Actually Depend On

A consumer may declare an interaction:

```text
Given: Product #42 exists
When:
  GET /v1/products/42
  Accept: application/json

Then:
  HTTP status = 200
  Content-Type compatible with application/json
  JSON.id is integer
  JSON.name is nonempty string
  JSON.priceMinor is integer >=0
  JSON.currency is supported code
```

Consumer tests use stubs to develop in parallel, after which **provider verification** must execute those same interactions against the real implementation. Tools like Pact can manage interactions and provider states, though contract testing does not require any single specific tool.

### 22.1. Controllable Provider States

- Product #42 exists.
- Product #99 has been deleted.
- User A has permission; User B does not.
- Order state is CREATED vs CONFIRMED.
- Old/new ETag states exist for concurrency tests.

The provider must set up these states in the test environment; never rely on incidental production data.

### 22.2. Do Not Overfit Dynamic Values

For `Location: /v1/orders/{id}`, consumer matchers should verify URI shape and valid ID rather than a fixed ID value. For JSON responses, check fields the consumer needs while allowing optional fields per policy.

## 23. Testing Cache Contracts: GET, ETag, 304, Vary

`GET` can be cached under HTTP rules. A read API contract should test **validator semantics**, not merely field presence.

### 23.1. First GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bút bi"}
```

### 23.2. Conditional GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v3"
Accept-Language: vi

```

If the matching representation has not changed, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Vary: Accept-Language

```

**`304` has no response content.** Tests should verify:

1. Resource is unchanged per fixture.
2. Status `304` when validator matches and conditions apply.
3. No response content.
4. Validator/cache metadata fields are appropriate.
5. When the resource changes, requests with the old validator return the new representation per rules.
6. If the representation varies by `Accept-Language`, `Vary` reflects this so caches do not mix variants.

### 23.3. Cache-Control no-cache Differs from no-store

- `no-store`: do not store the response per caching semantics.
- `no-cache`: response may be stored, yet must be validated before reuse per rules.
- `max-age`: representation freshness lifetime.
- `ETag`: validator, not a socket ID.
- `Vary`: cache variant selection.
- Browser memory cache HITs may generate **no network request**; origin behavior tests must avoid having results masked by caches.

### 23.4. Cache 304 Needs No Body Yet Still Involves a Request

A CDN revalidation `If-None-Match` can issue an upstream request and receive `304`; a fresh cache HIT may issue no upstream request. When reading logs, distinguish these two cases and actual protocol per hop.

## 24. Conditional Writes: If-Match and Preventing Lost Updates

Two clients read the same product and both want to update it. Failing to check preconditions can let client B overwrite client A's update.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Provider

    A->>S: GET /products/42
    S-->>A: 200, ETag "p42-v3"
    B->>S: GET /products/42
    S-->>B: 200, ETag "p42-v3"
    A->>S: PUT /products/42, If-Match "p42-v3"
    S-->>A: 200/204, new ETag "p42-v4"
    B->>S: PUT /products/42, If-Match "p42-v3"
    S-->>B: 412 Precondition Failed
```

Provider contract when using optimistic concurrency:

- `If-Match` must be evaluated before modifying the resource per HTTP conditional semantics.
- Stale validators return `412`, with business state left un-overwritten.
- If the API requires conditional requests and the client omits them, it may return `428 Precondition Required` per policy.
- `ETag` is an opaque validator; do not parse `v3` out of the string and treat it as a standard version number.
- Strong vs weak validators have different semantics; `If-Match` uses strong comparison per HTTP rules.

`409 Conflict` is for resource state conflicts; `412` is for failed preconditions. Do not swap these two codes arbitrarily in tests while ignoring the underlying cause.

## 25. Redirect Contract: 3xx Location and Method Semantics

A provider may redirect a relocated endpoint:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42
Content-Length: 0

```

Checks needed:

| Status | What to remember when following redirects |
| --- | --- |
| `301`/`302` | Legacy behavior may switch POST to GET in many clients |
| `303` | Clients normally follow with GET, except HEAD per rules |
| `307`/`308` | When following, **preserve method and body** |
| `304` | Not a Location redirect; it is cache revalidation |

Contract tests should disable auto-follow when checking intermediate responses, or record the entire redirect chain when following. If Location changes authority, check credential scope, TLS certificates, cookies, and URL allowlists.

### 25.1. Redirects Issue a Separate Request

`GET /v1/products/42` returning `308` followed by the client calling `GET /v2/products/42` is **two HTTP requests**. They may use two different connections/ALPN protocols. Tests must not collapse everything into final `200` and miss a broken redirect Location.

## 26. Idempotency and Retries: Verify Transactions, Not Just Headers

A `POST` request may have committed at the origin yet lost its response:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as Gateway
    participant O as Order Service
    participant DB as Database

    C->>G: POST /v1/orders + Idempotency-Key K
    G->>O: Forward POST
    O->>DB: COMMIT order #9001
    DB-->>O: COMMITTED
    Note over C,G: Connection reset / response never arrives
    O-->>G: 201 Created + Location
    Note over C: Uncertain whether operation completed
```

If the client resends POST without idempotency, **two orders** can be created.

### 26.1. Idempotency Tests Must Verify Server-Backed Semantics

1. Send POST with key `K` and payload `P`.
2. Confirm one logical order was created.
3. Resend `K` + `P` within the API's supported scope/time window.
4. Provider creates no second logical order; response matches published replay policy.
5. Resend `K` with a different payload `Q` and check the conflict/rejection policy.
6. Fire concurrent requests with the same key to catch races.
7. Verify key expiry/scope per contract; never assume infinite retention.
8. Do not log idempotency keys that can link PII if policy forbids it.

`Idempotency-Key` is an API-contract field; **the header alone does not guarantee exactly-once**. Client retry libraries, gateways, and service adapters also need **bounded attempts/backoff/jitter/total deadlines** to avoid amplifying load.

### 26.2. Retrying Safe/Idempotent Methods Still Needs Bounds

- `GET`/`HEAD` can be retried under control if the endpoint truly obeys safe semantics.
- `PUT`/`DELETE` are idempotent in intended effect, yet still require checking preconditions and responses/statuses after the first attempt.
- `POST`/`PATCH` are not idempotent by default and need an idempotency contract before retrying.
- A lost response **does not prove** the request never reached the origin.
- `425 Too Early` relates to early-data/replay policies; it is not a generic HTTP connection timeout.

## 27. Authentication and Authorization Are Part of the Contract, Not CORS

A test suite should separate:

| Scenario | Expectation |
| --- | --- |
| Missing credentials on protected endpoint | `401` with appropriate challenge |
| Invalid/expired credentials | `401` per policy |
| Valid credentials lacking scope | `403` or obfuscated `404` per policy |
| User A reads B's order | Neither representation nor existence leaked outside policy |
| Expired token on pooled HTTP connection | Authorization still checked; connection reuse never preserves auth |
| Browser CORS preflight | `OPTIONS` + CORS fields if policy supports |
| Credentials across new redirect origin | Never forward tokens/cookies outside scope |

### 27.1. CORS Is Not Authorization

`Access-Control-Allow-Origin` and `OPTIONS` preflight are browser cross-origin access mechanisms; they **do not replace backend authorization**. Postman/curl can invoke APIs outside CORS restrictions; the server must still enforce auth on every protected request.

### 27.2. Cookie/Set-Cookie

If the API relies on cookies, test attributes per contract/policy: `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, expiry. Do not merge multiple `Set-Cookie` headers with commas; never treat TCP connection identity as a user session.

### 27.3. Error Bodies Must Not Leak Secrets

`401`/`403`/`404`/`500` problem details must not accidentally leak JWTs, stack traces, SQL, credentials, or internal topology. Tests should use redaction patterns/invariants rather than raw secret snapshots.

## 28. HTTP/1.1, HTTP/2, and HTTP/3: Same Semantics, Different Wire

```mermaid
flowchart LR
    B["Browser"] -->|"H3 / QUIC"| E["CDN"]
    E -->|"H2 / TLS TCP"| G["Gateway"]
    G -->|"H1 / TCP/TLS"| O["Java Origin"]
```

A request can carry identical method/URI/header/representation semantics across three hops while:

- H1 uses request lines, `Host`, status lines, `Content-Length`/chunked framing, and hop-by-hop `Connection`.
- H2 uses `:method`, `:scheme`, `:authority`, `:path`/`:status`, HPACK/DATA/`END_STREAM`.
- H3 uses pseudo-headers, QPACK/DATA, and QUIC stream FIN.
- `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade`, `Proxy-Connection`, and connection-nominated fields **must not be forwarded verbatim** in H2/H3.
- `TE: trailers` is an exception **request field** with exact value `trailers`.
- API `/v1` does not mean HTTP/1.1; per-connection ALPN `h2`/`h3` does not dictate API routing.

**Do not write end-to-end contracts requiring H2/H3 to carry `Connection: keep-alive`.** Test field mapping/connection-specific rules at the L7 gateway with a dedicated suite; test HTTP semantics in consumer/provider tests.

### 28.1. A 200 Response Does Not Guarantee a Complete Body

If a stream resets or a QUIC connection closes after `:status=200` yet before `END_STREAM`/FIN, the transfer may be incomplete. Contract/integration tests for streaming/downloads must verify byte counts/checksums/completion, not just status headers.

### 28.2. Protocol/Version Is Not a Resource Contract Unless Published

A Java 17 client requesting HTTP/2 may receive HTTP/1.1 if negotiation fails. If the API only promises HTTPS and equivalent semantics, tests should not fail solely because the actual version differs. If H3 is a deployment requirement, test **transport capability/ALPN/QUIC** separately without mixing it into JSON schemas.

## 29. Distinguishing HTTP Statuses, Application Failures, and Transport Failures

An HTTP API contract test must know **when an HTTP response exists** and when none exists.

| Observation | Real HTTP response status? | How to test/log |
| --- | --- | --- |
| `200` + complete body | Yes | Status + schema + invariants |
| `400`/`404`/`415`/`422` | Yes | Error model, no unwanted mutation |
| `304` | Yes | No content, validator/cache semantics |
| `429 Too Many Requests` | Yes | Rate policy, optional `Retry-After` |
| `503 Service Unavailable` | Yes | Availability/error contract |
| `502`/`504` from gateway | Yes if gateway sent it | Separate upstream cause from downstream status |
| DNS resolution error | No | Client/network error separate category |
| TCP connect refused/timeout | No | Transport connect failure |
| TLS certificate/ALPN mismatch | No | TLS/protocol handshake failure |
| HTTP/2 `RST_STREAM` | Not a status itself | Stream-level protocol error |
| QUIC `CONNECTION_CLOSE` | Not a status itself | Transport-level close |
| `200` response headers then truncated body | Headers present, **incomplete** | Transfer failure, integrity/length |
| Pool acquire timeout before send | Not necessarily | Client resource/queue failure |

### 29.1. Do Not Treat status=0 as a Standard HTTP Status

An SDK/browser may represent network failures with `status=0` by convention. HTTP **defines no status code 0**. Contract tests and dashboards should separate `HTTP_ERROR_RESPONSE` from `NETWORK_FAILURE`/`TIMEOUT`/`PROTOCOL_ERROR`.

### 29.2. Errors Can Originate at Different Hops

If browser→CDN uses H3, CDN→gateway uses H2, and gateway→origin uses H1, a `504` may come from the gateway waiting on the origin even though the browser receives an H3 response. Correlation IDs and **per-hop** logs are required to know who generated the response.

### 29.3. Timings and Retries Can Mask Errors

An HTTP client may auto-retry GET after a connection reset, causing tests to observe only a final `200`. If a test verifies resilience, record **attempt counts**, prior errors, and elapsed budget rather than asserting only the final body. For POST, uncontrolled retries can duplicate side effects.

## 30. Payload Formats Beyond JSON: XML, Form, Multipart, Binary

Not all HTTP content is JSON. A contract may support:

| Media type | Data type | What to verify |
| --- | --- | --- |
| `application/json` | JSON document | Schema, Unicode, numeric precision |
| `application/problem+json` | Error details | Stable error type/code and HTTP status |
| `application/x-www-form-urlencoded` | Form fields | Percent/form encoding, repeated keys |
| `multipart/form-data` | File uploads + form parts | Boundary/part names/content types/sizes |
| `application/octet-stream` | Binary payload | Length/checksum/magic bytes |
| `text/csv` | CSV | Charset, delimiter, quoting, header semantics |
| `text/event-stream` | SSE streaming | Event framing, heartbeats, stream termination |
| `application/pdf` | Document | Media type, integrity/ranges/metadata if published |

### 30.1. Multipart Boundaries Are Not Fixed

An HTTP client sending multipart usually generates a random boundary. Tests must **not** assert a constant boundary string unless specifically promised by the API contract. Parse MIME parts and verify parts by name/type/length.

### 30.2. JSON Streaming Does Not Mean One Record per TCP Frame

HTTP/2 DATA frames and HTTP/3 DATA frames do not map 1:1 to JSON objects or business events. For NDJSON/SSE, use **application-level framing/parsers**. Test arbitrary chunk boundaries to ensure client parsers remain accurate.

### 30.3. Encoded Bytes Differ from Characters

In UTF-8, Vietnamese text contains multi-byte characters. Tests must never compare `Content-Length` with Java `String.length()`. When checking representation length, count octets in the actual encoding and content coding.

## 31. Compatibility Contracts: What Counts as a Breaking Change?

An API may want to evolve without breaking older consumers. Compare **contracts before and after**, not just controller git diffs.

### 31.1. Change Examples

| Provider change | Risk level | Why |
| --- | --- | --- |
| Add optional response field `shippingEstimate` | Usually compatible if consumers ignore unknown fields | Strict response parsers may still fail |
| Remove response field `priceMinor` needed by consumer | **Breaking** | Required contract piece removed |
| Change `priceMinor` integer → string | **Breaking** | Different schema/type |
| Change `status` enum `CREATED` → `NEW` | Potentially breaking | Consumer enum mapping |
| Add required request field `warehouseId` | **Breaking** | Old clients do not send it |
| Relax request accepted range `quantity≤99` → 199 | Usually non-breaking to old clients | Yet consumer assumptions need review |
| Tighten range `quantity≤99` → 10 | **Breaking** for clients sending 11..99 | Previously valid inputs now rejected |
| Change method `POST` → `PUT` | **Breaking** | Method semantics and request mapping |
| Change path `/v1/orders` → `/v2/orders` and delete old | **Breaking** | Old client URIs break |
| Change `201` → `200` on create | Breaking if status is contracted | Clients may rely on Location/201 |
| Remove promised `Location` on `201` | **Breaking** | Cannot discover new resource as before |
| Drop promised `ETag` or `Vary` | Potentially breaking | Conditional requests/cache variants |
| Change auth scope/credential requirements | Potentially breaking / security-significant | Old clients lose access |
| Add field only in error response | Depends on response parser | Strict clients may fail |
| Change `detail` wording, keep stable error type | Usually compatible if detail is not fixed | Overly strict snapshot tests still fail |
| Change HTTP/1.1 → HTTP/2 preserving semantics | Does not break HTTP business contract itself | Transport/client capabilities need separate testing |

**Compatibility is conditional**, depending on real consumers and compatibility policies. An "additive" change can still break clients using strict parsers or exhaustive enum switches.

### 31.2. Versioning Does Not Fix Breaking Changes Automatically

`/v2` enables an upgrade path, yet requires a migration strategy: maintaining `/v1` long enough, clear contract versions, deprecation notices/processes, tracking clients still on older versions, and parallel testing.

HTTP version `HTTP/2` and API path version `/v2` are **two separate versioning systems**. Do not rename paths simply because transport upgraded from H1 to H2.

### 31.3. Consumer Expectations Must Be Realistic

If a consumer uses `id` and `name` yet does not read `warehouseCode`, that consumer's private contract need require only two fields. The provider's public contract may still publish more fields. **Consumer-driven tests do not replace the provider's full public API spec**.

## 32. Schema Evolution: Nullability, Unknown Fields, Enums, Large Numbers

### 32.1. Optional Differs from Nullable

When adding a response field:

```json
{"id":42,"name":"Bút bi","discountPercent":null}
```

There are at least three states:

- Field absent.
- Field present with `null`.
- Field present with a valid number.

Primitive client models or strict parsers may handle these differently. Contracts/versioning must define optional/nullable semantics, defaults, and when fields appear.

### 32.2. Enums Need an Unknown-Value Policy

A consumer might receive a new `status` value `ON_HOLD`. If the client's switch handles only `CREATED`/`CONFIRMED`/`CANCELED` and throws an exception, adding an enum value on the provider can be breaking. Review schema enums/open enums and fallback handling per agreed policy.

### 32.3. Numeric Precision

JSON numbers can exceed JavaScript's safe integer range; JS clients risk losing precision on overly large IDs. If a public API uses 64-bit IDs, decide on integer vs string representation and test multi-platform consumers. **Never silently change integer → string without versioning/contract agreement.**

### 32.4. Timestamp Timezones

If a response publishes `createdAt` per RFC 3339 with offsets, test parsers accepting `Z` and allowed offsets without depending on the CI host's timezone. Never assert timestamps against system clock ±0 ms; use controllable clocks or reasonable tolerances.

## 33. Contract Test Coverage: Both Positive and Negative

A pragmatic matrix:

| Dimension | Positive | Negative/boundary |
| --- | --- | --- |
| Method | GET/POST right route | Unsupported method, `Allow` |
| URL path | Existing ID | Missing/malformed/encoded/trailing slash |
| Query | Valid filters/page | Missing/duplicate/out-of-range/unknown |
| Content-Type | application/json | text/plain, missing when required, unsupported charset |
| Accept | Supported media type | Unsupported media type, q=0, wildcard |
| Headers | Valid auth/validator/key | Missing/expired/duplicate/malformed |
| JSON | Valid required/type/range | null, extra fields, overflow, invalid encoding |
| Status | `200`/`201`/`204` | Defined `4xx`/`5xx` scenarios |
| Location | Valid created URI | Wrong resource/origin |
| Cache | ETag + matching 304 | Stale validator, variant mismatch |
| Redirect | 307/308 preserve method | Loops, unsafe credential forwarding |
| Retry | Safe GET, supported idempotency key | Duplicate POST/race/replay |
| Compatibility | Old consumer with new provider | Removed required field/type/enum change |
| Transport | H1/H2/H3 equivalence if supported | Reset/truncation/timeout with no status |

### 33.1. Do Not Measure Coverage by HTTP Status Counts Alone

Two tests both returning `200`—one verifying JSON/ETag accurately and one checking only status—do not carry equal value. Conversely, a single test with 20 assertions on one happy-path fixture still misses boundary bugs.

Coverage should consider **contract dimensions × scenarios × consumer/provider combinations**.

## 34. CI Pipeline: Contracts as a Compatibility Gate

```mermaid
flowchart TD
    A["Pull request: spec or provider code changes"] --> L["Lint OpenAPI/JSON Schema"]
    L --> S["Static spec breaking-change diff"]
    S --> U["Unit + schema validation tests"]
    U --> P["Provider contract tests/runtime"]
    P --> C["Verify consumer interactions"]
    C --> I["Integration/gateway negative and cache tests"]
    I --> G{"Regression or breaking change?"}
    G -->|"Yes"| F["Fail PR or require migration/version plan"]
    G -->|"No"| D["Stage/canary + monitoring"]
```

### 34.1. A Recommended Workflow

1. **Spec-as-code:** version-control OpenAPI/JSON Schemas.
2. Validate syntax, references, unique operation IDs, documented errors.
3. Create valid examples/fixtures for every required schema and boundary.
4. Run provider tests with test DB/state isolation.
5. Run consumer interaction tests or verify against the provider build.
6. Test proxy/gateway mapping where headers/framing may transform.
7. Diff old/new API specs, blocking changes classified as breaking.
8. Run compatibility matrix against still-supported SDKs/clients.
9. Deploy staged/canary, measuring HTTP status and error-model regressions.
10. Remove deprecated fields/endpoints only after executing a migration contract.

### 34.2. Do Not Make CI Flaky with Dynamic Data

- Never rely on the public internet to seed product #42.
- Never assert exact wall-clock times when clocks can be injected/controlled.
- Avoid test ordering dependencies across the suite.
- Never reuse idempotency keys across test runs/parallel workers where scopes can collide.
- Clean DB/cache state or run in isolated tenants.
- Never snapshot `Date`, request IDs, or random IDs as immutable constants.
- Retrying flaky tests **does not** fix root causes; investigate async/concurrency/timeouts.

### 34.3. When Consumers and Providers Deploy Independently

Consumer-driven contracts shine when teams deploy at different times. Manage contract versions, environment/branch states, provider verification results, and release rules. Never pass a "consumer mock" and deploy the provider without verifying against supported interactions.

## 35. Observability: When Contract Tests Pass Yet Production Differs

A gateway or CDN can alter responses compared to direct-origin tests. Log **enough information to trace** without leaking secrets.

```text
trace_id:         8ab... (abbreviated)
operation:        GET /v1/products/{id}
method:           GET
request_origin:   https://api.example.test
client_protocol:  HTTP/3
edge_cache:       MISS
upstream_protocol:HTTP/2
response_status:  200
response_mime:    application/json
schema_version:   product-response-v1
response_complete:true
contract_check:   PASS
```

These are **suggested** log field names, not a mandatory proxy standard.

### 35.1. Distinguish Error Classes

- Client input mismatch → `400`/`415`/`422` per API contract.
- Gateway routing mismatch → `404`/`502`/`504` or protocol errors depending on location.
- Provider schema regression → `200` yet wrong body types.
- Browser cached response → may produce no origin call.
- H3→H2→H1 translation → HTTP version differs per hop while semantics must hold.
- Truncated body → status headers arrived, response incomplete.
- Client auth token expired → `401` even when TCP connection remains reusable.

### 35.2. Redact Sensitive Information

Never log Authorization tokens, passwords, payment payloads, cookies, user emails, or raw problem details containing PII just to debug contracts. Use contract-check outcomes, policy-compliant hashed/correlated identifiers, and aggregated metrics.

## 36. A Playbook When the API Returns 200 Yet the Client Fails

Suppose a consumer reports "`GET /v1/products/42` returns 200 yet parsing fails":

1. Confirm the exact **request URI, method, query**, and actual endpoint.
2. Check whether a redirect chain or cached response intervened.
3. Inspect `Content-Type`/`Content-Encoding`; is the body truly JSON or compressed?
4. Was the response status truly 200 at the client hop, and was the **body complete**?
5. Parse the body with a JSON parser; rule out syntax/type mismatches.
6. Compare JSON against schema: required/nullability/enums/numeric precision.
7. Check consumer SDK version and unknown-field handling.
8. Compare the running provider build against the published OpenAPI version.
9. Check `Accept`/`Accept-Language` and `Vary`; is the client receiving a different variant?
10. Check whether a gateway/CDN mis-transformed `Content-Encoding`/`Content-Length`/headers.
11. Correlate trace IDs per hop, without conflating browser ALPN with origin.
12. Reproduce in a test fixture, add a regression contract test, and apply the root-cause fix.

### 36.1. Decision Tree

```mermaid
flowchart TD
    A["Consumer reports API failure"] --> B{"HTTP response status present?"}
    B -->|"No"| N["Network/TLS/connect/timeout/stream protocol error"]
    B -->|"Yes"| C{"HTTP status matches contract?"}
    C -->|"No"| S["Method/URL/auth/routing/status regression"]
    C -->|"Yes"| D{"Response fields valid?"}
    D -->|"No"| H["Content-Type/Location/ETag/Vary/encoding"]
    D -->|"Yes"| E{"Body complete and parseable?"}
    E -->|"No"| T["Framing, compression, truncation"]
    E -->|"Yes"| F{"Schema/invariants/consumer expectations?"}
    F -->|"No"| V["Provider/consumer compatibility regression"]
    F -->|"Yes"| G["Check cache/redirect/state/timing and business logic"]
```

## 37. Common Misconceptions

- **"Contract tests only need HTTP 200."** False. You need method/URL/fields/body/schema/status.
- **"HTTP 201 always means a valid JSON response."** False. Must check Content-Type/body/Location per contract.
- **"Snapshotting one response is enough."** False. Dynamic values, boundaries, and negative paths matter greatly.
- **"Passing mocks prove the provider runtime works."** False.
- **"Provider tests replace all consumer expectations."** False.
- **"GET is allowed to create orders as long as it returns 200."** False, violates safe semantics.
- **"Idempotent PUT/DELETE means two responses must be identical."** False.
- **"HEAD must return `{}` like GET."** False. HEAD has no response content.
- **"Unsupported methods must always return 500."** False, 405/501 semantics exist.
- **"405 does not need Allow."** False.
- **"API /v1 means HTTP/1.1."** False. API version differs from HTTP transport version.
- **"Paths and queries are always case-insensitive."** False; follow URI/parameter contracts.
- **"Query keys cannot repeat."** False.
- **"Percent-encoded slashes are always handled identically by every proxy."** False.
- **"Field name Content-Type must always preserve exact capitalization on the wire."** False.
- **"Content-Type and Accept mean the same thing."** False.
- **"Accept-Encoding: gzip forces the server to compress every response."** False.
- **"Content-Length equals Java String.length()."** False.
- **"JSON null equals an absent field."** False.
- **"JSON string `"2"` equals integer `2`."** False.
- **"JSON object property order is part of the contract."** Usually false.
- **"additionalProperties:false is always good on responses."** Not necessarily; hurts forward compatibility.
- **"422 is mandatory for every validation error."** False, depends on contract.
- **"400 is mandatory for every business conflict."** False.
- **"204/304 must have a JSON body to validate."** False.
- **"ETag is a version number for parsers to dissect."** False, ETag is an opaque validator.
- **"`Cache-Control: no-cache` means do not store the response."** False.
- **"`Vary` is unnecessary when representation depends on Accept-Language."** Causes cache variant bugs.
- **"307/308 redirects may arbitrarily switch POST to GET."** False when following per semantics.
- **"Idempotency-Key alone guarantees exactly-once."** False.
- **"POST timeout proves the server did not commit."** False.
- **"401 and 403 are interchangeable statuses."** False, auth semantics differ.
- **"CORS replaces API authorization."** False.
- **"200 response headers prove the body is complete."** False.
- **"H2/H3 must carry Connection: keep-alive like H1."** False.
- **"ALPN h3 can be inferred from /v3 API paths."** False.
- **"TCP reset always comes with HTTP 502."** False; there may be no HTTP response.
- **"Adding an optional response field is always compatible with every consumer."** Not certain for strict parsers.
- **"Changing integer to string never affects clients."** False.
- **"Adding more assertions guarantees good coverage."** Insufficient.
- **"Passing CI tests mean production CDNs/gateways are also right."** Test/monitor at the right tiers.

## 38. Pre-Merge / Pre-Deploy Checklist for API Changes

1. Have operation/method/path/query contracts been intentionally updated?
2. Do path parameters have types/ranges and encoding/canonicalization policies?
3. Are request fields' required/optional/duplicate/accepted media type rules defined?
4. Does the request body schema check missing/null/type/range/unknown keys?
5. Do response status lists and `Location`/`Allow`/`WWW-Authenticate` match semantics?
6. Are response representation schemas, content encodings, sizes, and charsets accurate?
7. Is the error model standard/stable without leaking stack traces or credentials?
8. Are header casing/normalization appropriate for H1/H2/H3 without forwarding hop-by-hop fields?
9. Is content negotiation consistent across `Accept`/`Accept-Language`/`Vary`?
10. Are cache `ETag`/`If-None-Match`/`304` and freshness rules tested?
11. Do conditional writes `If-Match`/`412` prevent lost updates if supported?
12. Do `3xx Location` redirects avoid leaking credentials and preserve method semantics?
13. Are auth/security policies and unauthorized access tests included?
14. Are idempotency key scopes, duplicates/races, and changed-payload behaviors tested?
15. Are retry budgets and transport failure classifications in place?
16. Is content body completeness/truncation handled?
17. Are OpenAPI/JSON Schemas valid, with versions/required fields synchronized?
18. Have consumer-driven tests been verified against the new provider build?
19. Has a compatibility diff flagged breaking changes and a migration plan?
20. Are CI fixtures isolated without hardcoding dynamic IDs/times?
21. Is gateway/CDN behavior tested properly when routing/caching changes?
22. Do logs/metrics separate HTTP response failures from network errors?
23. Is there a staged rollout/rollback measuring error/schema regressions?
24. Are negative/security tests kept strictly within authorized environments?

## 39. Self-Check Exercises

**Scenario A.** A provider returns `201` on POST yet omits `Location` even though the public API declares that field required. Does the test pass?

**Scenario B.** Response is `201` with body `{"quantity":"2"}`, while the contract specifies an integer. What error is this?

**Scenario C.** A consumer test uses a mock returning a proper integer, whereas the real provider returns a string. Why did the consumer test still pass?

**Scenario D.** An HTTP `200` response contains `Content-Type: text/plain`, while the body is JSON and the contract requires a JSON content type. Does it pass?

**Scenario E.** `GET /v1/orders/create` inadvertently creates an order. Which property does it violate?

**Scenario F.** Two `PUT` calls produce the identical final resource, yet the first returns `201` and the second `204`. Can it still be idempotent?

**Scenario G.** `HEAD /v1/products/42` includes a JSON body. Does this conform to HEAD semantics?

**Scenario H.** `PUT /v1/orders` is disallowed and the server returns `405` without `Allow`. What is missing?

**Scenario I.** A client sends `/v1/products/abc`; the API documents malformed IDs → `400`, yet the provider returns `500`. What should tests catch?

**Scenario J.** Query `tag=a&tag=b` has the proxy retain only `tag=b`, whereas the contract requires a list of both. Where is the bug?

**Scenario K.** A path segment contains percent-encoded Unicode; the gateway and origin decode it differently. Which test group should be added?

**Scenario L.** Do `Content-Type: application/json` and `Accept: application/pdf` share the same meaning?

**Scenario M.** Client sends `Accept: application/xml`, only JSON is supported, and the contract documents returning `406`. Provider returns JSON `200`. Conclusion?

**Scenario N.** A request has `Accept-Encoding: gzip` yet the response is uncompressed JSON. Does this automatically violate the HTTP contract?

**Scenario O.** An H2 response shows lowercase `content-type`. A test demands literal capitalized `Content-Type`. Which side is wrong?

**Scenario P.** Request JSON has `quantity:null` while schema specifies `type: integer`, required. Valid?

**Scenario Q.** Do `{"quantity":2}` and `{"quantity":"2"}` have the same type?

**Scenario R.** Two JSON objects differ only in key order. Should a contract test fail?

**Scenario S.** The response contract permits optional fields and the provider adds `shippingEstimate`. When can this still break?

**Scenario T.** Request schema has `additionalProperties:false` and the client sends misspelled field `quantitiy`. What is expected?

**Scenario U.** A response has `204 No Content` yet carries body `{}`. How should tests handle this?

**Scenario V.** A `304` response carries a 100-byte JSON body. Valid?

**Scenario W.** Conditional GET `If-None-Match` matches the current ETag. Why is `304` useful?

**Scenario X.** A cache serves the English name to an `Accept-Language: vi` request because it failed to separate variants. Which field should be checked?

**Scenario Y.** `If-Match` with a stale ETag on update returns `200` and overwrites the resource. What went wrong?

**Scenario Z.** A `307` redirect after POST causes the client to send GET. Does this obey redirect semantics?

**Scenario AA.** A `308 Location` points to another host and the client forwards the Authorization token indiscriminately. What is the risk?

**Scenario AB.** POST committed yet the response was lost; the client retries without idempotency. Consequence?

**Scenario AC.** Sending the same idempotency key and payload twice. What must the deduplication contract verify?

**Scenario AD.** Reusing an idempotency key with a different payload. How should the provider behave?

**Scenario AE.** Provider adds a new required request field. Why is this breaking for older consumers?

**Scenario AF.** Changing response `priceMinor` from integer to string. How can it break consumers?

**Scenario AG.** A 64-bit JSON ID is parsed as a JS number by a JavaScript consumer, corrupting the value. What must the contract decide?

**Scenario AH.** How are `401 Unauthorized` and `403 Forbidden` distinguished?

**Scenario AI.** A browser cannot call the API due to CORS, yet curl succeeds. Does that mean backend authorization is right?

**Scenario AJ.** An H3 client receives HTTP status `200` via a CDN while the Java origin logs H1. Can both be right?

**Scenario AK.** A test requires HTTP/2 HEADERS to contain `Connection: keep-alive`. How should the test be fixed?

**Scenario AL.** Java 17 HttpClient is configured for HTTP_2 yet `response.version()` is `HTTP_1_1`. Is the JSON contract automatically broken?

**Scenario AM.** TCP resets before receiving a response and the SDK records `status=0`. Is there an HTTP status 0?

**Scenario AN.** Client sees `:status=200`, yet the QUIC stream resets before FIN and the body is truncated. Success?

**Scenario AO.** A shell script checks only curl exit code 0 on a `422` response. Why can it draw a false conclusion?

**Scenario AP.** An API test hardcodes order ID=9001 and fails when 9002 is generated. Did the provider break the contract?

**Scenario AQ.** Product list has no sorting contract, yet tests assert an exact order. Why is the test flaky?

**Scenario AR.** Provider OpenAPI was updated, yet runtime returns fields differing from the schema. Which gate catches this?

**Scenario AS.** Provider contract passes directly against origin, yet CDN cache serves the wrong-language variant. What test is missing?

**Scenario AT.** A `POST` regression appears only under concurrency with the same idempotency key. Which test should be added?

### Suggested Answers

1. **A:** No. `Location` is required per contract yet missing.
2. **B:** Schema/type mismatch integer→string even though status `201` is right.
3. **C:** Stub-only tests do not verify the provider runtime; provider verification is needed.
4. **D:** No. Content-Type is part of the contract.
5. **E:** Safe semantics of GET; crawlers/prefetching can trigger side effects.
6. **F:** Yes. Idempotency concerns intended effects, not identical status codes.
7. **G:** No. HEAD has no response content.
8. **H:** `405` must carry the `Allow` field.
9. **I:** Provider violated documented status/error mapping.
10. **J:** Query parsing/normalization failed to preserve repeated parameters per contract.
11. **K:** URI percent-encoding/path normalization and proxy–origin integration tests.
12. **L:** No. Content-Type is the representation sent; Accept is the desired response.
13. **M:** Provider violated the published negotiation policy.
14. **N:** Not automatically wrong. Accept-Encoding permits gzip without mandating it.
15. **O:** The test is wrong. H2/H3 encode lowercase field names; semantics are case-insensitive.
16. **P:** No. Null is not an integer.
17. **Q:** No. Number/integer differs from string.
18. **R:** No, if object semantics are equivalent and the contract does not fix key order.
19. **S:** Strict consumer parsers may reject unknown fields; a compatibility policy is needed.
20. **T:** Reject/validation error per strict input contract.
21. **U:** `204` must not contain response content; contract tests must catch this.
22. **V:** No. `304` has no response content.
23. **W:** Revalidation lets caches reuse stored representations, saving bytes.
24. **X:** `Vary: Accept-Language` and actual representation selection/cache key.
25. **Y:** Violates conditional updates/`If-Match`; stale preconditions typically return `412` per rules.
26. **Z:** No. `307`/`308` preserve method and body when followed.
27. **AA:** Credential leak / cross-origin authorization policy violation.
28. **AB:** Can create duplicate orders; server-backed idempotency/reconciliation is needed.
29. **AC:** No additional logical order created within scope/time window; replay behavior matches contract.
30. **AD:** Reject/conflict per documented idempotency policy; never mix two operations.
31. **AE:** Old clients do not send the new required field, so previously valid requests get rejected.
32. **AF:** Strongly typed consumers/validators/serialization no longer match types.
33. **AG:** Representation/string-vs-number precision and multi-platform compatibility.
34. **AH:** 401 is authentication/challenge context; 403 is access forbidden per semantics.
35. **AI:** No. CORS is browser access policy; auth still needs separate verification.
36. **AJ:** Yes. HTTP version applies per hop across proxies.
37. **AK:** Remove forbidden field assertion; test connection semantics via H2 stack/controls if needed.
38. **AL:** Not automatically wrong. HTTP version preference/negotiation differs from the business content contract.
39. **AM:** No. `status=0` is an SDK convention, not an HTTP status.
40. **AN:** No. Transfer was incomplete even though headers carried `200`.
41. **AO:** curl can exit 0 on HTTP 422 because transport succeeded; read `http_code`.
42. **AP:** Not necessarily; the test overfit a dynamic ID and should check shape and query the resource.
43. **AQ:** Ordering is not promised; backend paging/DB order may validly vary.
44. **AR:** Runtime provider conformance/contract tests, not just OpenAPI linting.
45. **AS:** Gateway/CDN cache variant integration test covering `Vary`/content negotiation.
46. **AT:** Concurrent duplicate-key/replay integration test checking business state.

## 40. Standards References and Further Practice

| Reference | Topics to consult |
| --- | --- |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | Methods, statuses, fields, preconditions, content negotiation, redirects |
| [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) | Cache-Control, Vary, validators, freshness |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | Request/response framing, connection fields |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | Pseudo-headers, streams, header restrictions |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | QUIC request streams, protocol semantics |
| [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) | `application/problem+json` error representation |
| [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) | Scheme/authority/path/query/fragment |
| [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html) | Operations/schemas/requestBody/responses/headers |
| [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) | Types, required, ranges, composition, validation |
| [RFC 3339 — Date/Time Format](https://www.rfc-editor.org/rfc/rfc3339) | Date-time interoperability when schemas use timestamps |

The documents above are conceptual/standards sources; test setups, Spring/Java/curl options, and real behaviors must be checked against the **running version**. Avoid treating line numbers or screenshots as wire-protocol proof without accurate traces.

---

**Remember:** **An API contract test does not merely assert status 200/201; it must verify method, URL/route/query, request/response fields, body schema, status, HTTP semantics, and business invariants.** Document positive/negative/boundary cases explicitly, use JSON Schema/OpenAPI to specify required fields/types/ranges, and **always verify the provider runtime**: consumer mocks alone do not prove the provider is right. Verify `Content-Type` separately from `Accept`, `401` separately from `403`, `204`/`304` **have no response content**, `405` requires `Allow`, `201`/`Location` follow the published contract, `ETag`/`Vary` govern caching, and `If-Match` guards concurrency. **Do not hardcode IDs/timestamps/JSON object key order**, do not confuse API `/v1` with HTTP/1.1, and do not demand `Connection: keep-alive` in HTTP/2/3. When responses fail, separate **network errors** from HTTP statuses, verify **complete bodies**, and **never retry POST blindly** when transactions may already have committed. Wire OpenAPI/JSON Schema, consumer-driven interactions, provider verification, and compatibility gates into CI to catch breaking changes before deployment.
