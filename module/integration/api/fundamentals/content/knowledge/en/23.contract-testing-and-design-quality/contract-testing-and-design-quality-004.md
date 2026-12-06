# Testing Happy Paths, Boundary Values, and Invalid Requests

An integration partner integrates an ordering API and tries calling `POST /v1/orders` with a valid order. The API returns `201 Created` and the UI displays “Order placed successfully,” so the team concludes the API is ready. Yet after launch, orders with quantity 0 are still accepted, a request missing the `items` field is treated as an empty order, a client retry after a timeout creates two orders, and when a token lacks permissions, the server accidentally exposes another tenant's order. **A single happy-path test is not enough to prove the communication contract is upheld.**

API contract testing must answer three groups of questions before deployment:

1. **Happy path**: are valid requests accepted, returning the right HTTP status, headers, representation, and business effect?
2. **Boundary values**: are values sitting right on the edges of lengths, numeric ranges, element counts, nullability, payload sizes, and states handled as promised?
3. **Invalid requests / negative paths**: does the API reject bad requests consistently and securely, with stable error codes and **without creating unintended side effects**?

This lesson belongs to the chapter **Contract Testing and Design Quality Evaluation** of the **INTEGRATION_API_FUNDAMENTALS** module. The module builds a foundation for designing APIs as communication contracts between systems: from request–response, data formats, and HTTP to errors, versioning, compatibility, security, reliability, and performance. Thus, rather than merely writing tests that run, we learn how to **turn a contract into verifiable assertions** before producer and consumer deploy independently.

Endpoints, tokens, prices, limits, times, and application statuses in this lesson are **illustrative data**, not standards applicable to every API. Several HTTP codes have multiple valid uses; once a convention is chosen for an API, document it clearly in the contract and test consistently.

## 1. How Does Contract Testing Differ from Testing a Function?

A unit test can confirm that `calculateTotal()` returns 697000 for two products. Yet a real consumer communicating over **HTTP** also needs to know:

- `POST` or `PUT`, and which URI and query parameters are supported?
- Are `Authorization`, `Content-Type`, `Accept`, and `Idempotency-Key` headers required, and how are they interpreted?
- What required, optional, nullable, enum, and bounded fields exist in the request body?
- Does the response return `201` or `200`, and is `Location` included?
- Is the body schema `application/json` or `application/problem+json`?
- Do errors have stable HTTP status, `type`, `code`, and retry rules?
- After a failed request, did the system **truly create no order**?

Contract testing checks the **communication boundary** between two systems, where most integration assumptions surface.

| Test Type | Primary Target | Example |
| --- | --- | --- |
| Unit test | Individual function, service, validator | `quantity=0` rejected by validator |
| Schema test | Whether request/response fits OpenAPI/JSON Schema | `items` is array; `total.amount` is string |
| **Provider contract test** | Real API server executing the published contract | Valid `POST` returns `201`, `Location`, and valid body |
| **Consumer contract test** | Provider promises depended on by a specific client | Accounting SDK needs accurate `total.amount` and `status` |
| Integration test | Multiple components running together | Gateway → auth → orders service → database |
| End-to-end test | Business flow from client to outcome | Place order → read order → status and total match |
| Nonfunctional test | Performance, load, resilience, security | `429` on quota exceeded, no token leaks |

These layers complement one another. **Valid schema does not prove the right business outcome**, and a green E2E test does not prove boundary and error cases are handled.

### 1.1. “Contract Compliance” Has Multiple Assertion Layers

```mermaid
flowchart TD
    REQ["Consumer request"]
    P["HTTP protocol<br/>method, URI, headers, media type"]
    S["Schema<br/>type, required, bounds, null"]
    B["Business behavior<br/>identity, permissions, side effects"]
    R["Response contract<br/>status, headers, body, errors"]
    C["Consumer understands and uses response"]
    REQ --> P --> S --> B --> R --> C
```

A strong test typically covers at least two perspectives:

1. **Wire contract**: are exchanged bytes/fields/headers/status codes accurate?
2. **Observable behavior**: are resources and side effects after the call right?

For example, an invalid `POST` returning `422` while still creating an order in the database is a **critical failure**, even if the error body is schema-valid.

## 2. Choosing a Consistent Sample Contract for Test Design

Consider the Orders API:

- `POST /v1/orders` creates an order.
- `GET /v1/orders/{orderId}` reads an order per caller permissions.
- All requests use HTTPS with an appropriate bearer access token.
- Order creation requires `Idempotency-Key` so retries create no duplicates during the key retention window.
- Pricing comes from the **server-side catalog**, never trusting caller-sent prices.
- Returned money amounts are **decimal strings** in VND, e.g., `"697000.00"`, avoiding JSON floating-point pitfalls.

### 2.1. A Standard Valid Request

```http
POST /v1/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 22c28b8e-26d4-4a31-89de-d9f65d82cb7f

{
  "externalOrderId": "shop-1042",
  "customerId": "cus_203",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "note": "Deliver after 18:00"
}
```

Suppose the **catalog test fixture** specifies `SKU-ABC123` has unit price 299000 VND and `SKU-DEF456` has unit price 99000 VND, with no taxes, discounts, or shipping fees:

\[
2 \times 299000 + 1 \times 99000 = 697000\ \text{VND}.
\]

### 2.2. Standard Success Response

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_1042
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord_1042",
  "externalOrderId": "shop-1042",
  "status": "created",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "total": {"amount": "697000.00", "currency": "VND"},
  "createdAt": "2026-11-27T10:00:00Z"
}
```

**`id`, `createdAt`, and totals are determined by the server.** Tests should not hardcode `ord_1042` across runs when IDs are dynamically generated; instead, assert pattern/shape, capture the ID from the response, and use it to read back.

### 2.3. Data Rules of the Example

| Location | Published Rule |
| --- | --- |
| `externalOrderId` | Required; string of 1–64 ASCII characters `A-Z a-z 0-9 _ -` |
| `customerId` | Required; non-empty string, caller must be authorized to create orders for the customer |
| `items` | Required; array of **1–20** items |
| `items[].sku` | Required; `SKU-` followed by **3–12** `A-Z 0-9` characters |
| `items[].quantity` | Required; **integer from 1 to 100**, inclusive |
| SKUs in `items` | Duplicate SKUs are disallowed within one request |
| `note` | Optional; if present, string or `null`; string **0–200 Unicode code points** |
| Unknown fields | Rejected per closed schema policy (`additionalProperties: false`) |
| Request body | Valid JSON, max **16 KiB decoded body** in this example |
| `Idempotency-Key` | Required on `POST`; string of **16–128 ASCII characters** per illustrative policy |
| `total.amount` in response | Decimal string, VND in dong units, matching catalog fixture |
| `createdAt` | RFC 3339 instant with offset; example uses `Z` |

**Not all constraints live in JSON Schema.** Unique SKUs, tenant permissions, stock availability, business uniqueness, and idempotency may require dedicated validation/application logic.

### 2.4. Error Rules for the Example

| Situation | Example API HTTP Status | Application Error Code |
| --- | --- | --- |
| Syntactically invalid JSON body | `400 Bad Request` | `MALFORMED_JSON` |
| Missing `Idempotency-Key` or malformed required header | `400 Bad Request` | `INVALID_REQUEST` |
| Syntactically valid JSON violating schema/field limits | `422 Unprocessable Content` | `VALIDATION_FAILED` |
| Body larger than limit | `413 Content Too Large` | `REQUEST_TOO_LARGE` |
| Unsupported `Content-Type` | `415 Unsupported Media Type` | `UNSUPPORTED_MEDIA_TYPE` |
| Missing/invalid/expired bearer token | `401 Unauthorized` | `UNAUTHORIZED` |
| Authenticated caller lacking permission | `403 Forbidden` | `FORBIDDEN` |
| Nonexistent ID or hidden per policy | `404 Not Found` | `ORDER_NOT_FOUND` |
| Duplicate `externalOrderId` violating uniqueness policy | `409 Conflict` | `ORDER_CONFLICT` |
| Same idempotency key with different fingerprint/payload | `409 Conflict` | `IDEMPOTENCY_KEY_CONFLICT` |
| Rate-limited request | `429 Too Many Requests` | `RATE_LIMITED` |

These status choices **are an example contract**. Either `400` or `422` can be used for certain validation errors depending on the API; what matters is **never mixing them inconsistently** across endpoints, versions, or environments.

## 3. Thinking About Test Coverage: More Than One Valid Example

A helpful technique is partitioning the input space into **equivalence classes**: values expected to be handled identically by a rule.

Example with `quantity`:

| Class | Illustrative Values | Expectation |
| --- | --- | --- |
| Below min | `0`, `-1` | Invalid |
| At min | `1` | Valid |
| Inside range | `2`, `50` | Valid |
| At max | `100` | Valid |
| Above max | `101`, `100000` | Invalid |
| Wrong type | `"2"`, `true`, `null`, `2.5` | Invalid |
| Missing | Absent `quantity` | Invalid |

Instead of randomly generating a million numbers, choose representatives from each class to check, then focus on **behavioral transition boundaries**.

### 3.1. Boundary Values: Below, At, and Above Thresholds

For an integer range `[min, max]`, a standard test set is:

```text
min-1  -> invalid
min    -> valid
min+1  -> valid
max-1  -> valid
max    -> valid
max+1  -> invalid
```

With `quantity` from 1 to 100:

```text
0  invalid; 1 valid; 2 valid
99 valid; 100 valid; 101 invalid
```

Testing thresholds alone is not enough. Add **wrong types, null, missing, decimals, overflow**, and cross-field relationships.

### 3.2. String Data: Length Is Not Just Byte Count

`externalOrderId` allows only ASCII, so character length and UTF-8 bytes match for valid cases. However, `note` allows Unicode: an emoji can take multiple UTF-8 bytes, and JavaScript `String.length` counts UTF-16 code units. JSON Schema `maxLength` is defined in **Unicode code points**; applications must count properly or publish a justified alternative limit.

Beyond length, test:

- Empty string `""`, one character, exact max, max+1.
- Leading/trailing whitespace and whitespace-only; is trimming performed?
- Accented Vietnamese, emojis, combining marks, and Unicode normalization.
- Quotes, backslashes, newlines, control characters after JSON escaping.
- Pattern matching: allowed charset, lowercase/uppercase, `-`/`_`.
- Numeric-looking strings with leading zeros.
- Payload byte limit **separate** from character count.

For instance, `"a"` repeated 200 times is a **valid boundary** for `note` by code-point count; 201 is invalid. Yet 200 emojis can also be **valid under maxLength** despite taking far more bytes. Do not accidentally let a byte limit act as an undocumented maxLength.

### 3.3. Are Missing, Null, and Empty the Same Case?

No. For optional and nullable `note`:

```json
{"externalOrderId":"shop-1042","customerId":"cus_203","items":[{"sku":"SKU-ABC123","quantity":1}]}
```

```json
{"externalOrderId":"shop-1042","customerId":"cus_203","items":[{"sku":"SKU-ABC123","quantity":1}],"note":null}
```

```json
{"externalOrderId":"shop-1042","customerId":"cus_203","items":[{"sku":"SKU-ABC123","quantity":1}],"note":""}
```

In this example contract, **all three forms are schema-valid**. However, business semantics must define whether `PATCH` distinguishes “leave note unchanged,” “clear note,” and “empty note”; for `POST` here, missing and null may normalize to “no note,” without forcing empty string to become null.

For `items`, which is required and non-null, **missing**, `null`, and `[]` are all invalid, yet for **different reasons**. Tests must verify error classification and field paths to avoid “passing just because any 4xx was returned.”

## 4. Happy Path: From Valid Request to Readable Resource

A solid happy-path test goes well beyond `status === 201`.

### 4.1. Assertions for `POST /v1/orders`

| Layer | Assertion |
| --- | --- |
| HTTP | Status `201 Created`, `Content-Type: application/json` |
| Header | `Location` is a URI reference pointing to the new order within allowed scope |
| Body | Matches `OrderResponse` schema; server-issued `id`; `status=created` |
| Data | `externalOrderId`/`items` match input semantics |
| Calculation | `total.amount = "697000.00"` per catalog fixture |
| Permissions | Response contains only fields caller is authorized to see |
| Effect | Exactly **one** new order created |
| Follow-up | `GET` on `Location` returns `200` and the same order |
| Idempotency | Retry with same key and payload returns outcome per policy **without creating a second order** |

Counting side effects via a test database fixture or lookup API requires isolation. Never run tests against production with real orders or share `externalOrderId` values across runs, which makes tests flaky.

### 4.2. Happy Path When Reading an Order

```http
GET /v1/orders/ord_1042 HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_1042",
  "externalOrderId": "shop-1042",
  "status": "created",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "total": {"amount": "697000.00", "currency": "VND"},
  "createdAt": "2026-11-27T10:00:00Z"
}
```

Do not assert only that GET returns `200`. Check **ID, types, required fields, values, read permission, and consistency** per published policy. If reads use eventual consistency, the contract must state it and tests must verify allowed staleness/delay rather than assuming immediate GETs always return the order.

### 4.3. Distinct Valid Happy Paths

Even valid requests have variants:

- One item, minimum quantity.
- Multiple items up to the limit of 20, high yet valid total.
- `note` omitted, `null`, empty string, or Unicode.
- Two different orders in the same tenant with different idempotency keys.
- Same order read by roles with different permissions, verifying field visibility per contract.
- Clients using published `Accept` and `Content-Type`; never assume all clients behave identically.
- After a valid retry, the provider returns the **stored outcome** of the original request without creating duplicates.

Do not write only one “standard happy path” test; valid cases at **valid boundaries** often uncover the most bugs.

## 5. Boundary Testing by Schema Layer

### 5.1. Boundary of the `items` Array

`items` requires a minimum of 1 and maximum of 20 items:

| Item Count | Expectation | Why |
| ---: | --- | --- |
| Missing | Invalid | Required |
| `null` | Invalid | Not an array |
| 0 | Invalid | Below `minItems=1` |
| 1 | Valid | At min |
| 2 | Valid | Just above min |
| 19 | Valid | Just below max |
| 20 | Valid | At max |
| 21 | Invalid | Above max |

To test 20 valid items, use **20 distinct SKUs matching the pattern and seeded in the test catalog**. Generating 20 items with the same SKU triggers a duplicate error before hitting `maxItems`, failing to test the array-size limit.

### 5.2. Boundary of `quantity`

```json
{"sku":"SKU-ABC123","quantity":1}
```

```json
{"sku":"SKU-ABC123","quantity":100}
```

are both valid. Conversely, `0`, `-1`, `101`, `1.5`, `"1"`, `true`, or `null` are rejected.

Note that JSON Schema `type: integer` checks integer value numerically; `1.0` represents an integer in many JSON Schema validators even with a lexical decimal point. **Do not assume every validator rejects `1.0`** unless the API also publishes a strict lexical/serialization rule. Tests must reflect committed behavior rather than tying to one parser library.

### 5.3. Boundary of the `sku` Pattern

Per the illustrative rule `^SKU-[A-Z0-9]{3,12}$`:

| SKU | Expectation at Pattern Layer | Notes |
| --- | --- | --- |
| `SKU-ABC` | Valid | Three suffix chars, at min |
| `SKU-ABCDEFGHIJKL` | Valid | Twelve suffix chars, at max |
| `SKU-AB` | Invalid | Two suffix chars |
| `SKU-ABCDEFGHIJKLM` | Invalid | Thirteen suffix chars |
| `SKU-abc` | Invalid | Lowercase disallowed |
| `SKU-ABC_DEF` | Invalid | Underscore not allowed in suffix |
| `ABC-123` | Invalid | Wrong prefix |
| `SKU-ABC` validly formatted yet absent | May return `422` per catalog validation | Schema-valid does not mean business-valid |

**Separate pattern tests from existence tests:** use seeded valid SKUs for pattern testing, and a pattern-valid nonexistent SKU for business-error testing.

### 5.4. Boundary of External Order ID

`externalOrderId` allows 1–64 ASCII characters. Test:

- Length 0 → invalid; lengths 1 and 64 → valid; length 65 → invalid.
- Allowed characters `a-z A-Z 0-9 _ -`.
- Spaces, emojis, or Vietnamese diacritics → invalid under the **example pattern**, even though valid UTF-8 JSON.
- Duplicate ID in the same tenant per uniqueness policy → `409`, not schema `422`.
- Same ID in another tenant: whether allowed depends on published uniqueness scope.

### 5.5. Boundary of Body Bytes

A body can have short character-count Unicode strings with many UTF-8 bytes. The example API has a **16 KiB decoded body limit**; test:

1. JSON request with UTF-8 bytes just under the limit.
2. Exactly 16 KiB if implementation defines the limit as **≤16 KiB**.
3. One byte over the limit.
4. Body without `Content-Length`, sent via chunked/streaming transfer.
5. Small compressed payload expanding past the limit if request content coding is supported.
6. Schema-valid JSON exceeding the body limit; the error must reflect the **enforced size limit**.

A request cannot **both obey every field max length** and hit 16 KiB of decoded body if the full schema caps out below that size. Calculate reachability first: if no schema-valid request can reach the limit, 413 tests can use an ingress-oversized body, without falsely claiming to test a “valid payload above the byte limit.”

## 6. Negative Paths: Errors Must Be Designed, Not Accidental

For APIs, invalid requests can originate from:

- **Protocol**: method, URI, query/headers, media type.
- **Syntax**: truncated JSON, trailing commas, invalid byte encoding.
- **Schema**: missing, wrong type, out of range, unknown properties.
- **Business rules**: nonexistent SKU, duplicate SKU, out of stock, duplicate external ID.
- **Authentication/authorization**: missing/invalid token, missing scope, wrong tenant.
- **System state**: idempotency conflict, concurrency, rate limit, dependency failure.

A good negative test specifies **the expected error and that no data is written**, instead of merely `assert(status >= 400)`.

### 6.1. An RFC 9457 Problem Details Error

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_e3c4

{
  "type": "https://api.orders.example/problems/validation-failed",
  "title": "Invalid order data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "OUT_OF_RANGE",
      "message": "quantity must be between 1 and 100"
    }
  ]
}
```

In this example, `code` and `errors` are **API extensions**, not mandatory fields of Problem Details. `title` and `message` may be translated or reworded; clients should branch on stable `type`/`code` and field path rather than exact localized prose comparisons.

For malformed JSON where fields cannot be parsed, the API can return `MALFORMED_JSON` without `errors.path`. Do not try to construct a JSON Pointer path when the payload has not parsed.

### 6.2. Do Not Test Errors with a Single Status Code

| Request | Why Invalid | Example Expectation |
| --- | --- | --- |
| Body `{"items":[}` | Invalid JSON | `400 MALFORMED_JSON` |
| `items=[]` | Violates `minItems` | `422 VALIDATION_FAILED` |
| `quantity=0` | Out of range | `422 VALIDATION_FAILED` |
| `quantity="2"` | Wrong type | `422 VALIDATION_FAILED` |
| `items` has two identical SKUs | Business invariant | `422 DUPLICATE_SKU` |
| Pattern-valid SKU missing from catalog | Referential business validation | `422 UNKNOWN_SKU` |
| `Content-Type: text/plain` with JSON body | Unsupported media type | `415 UNSUPPORTED_MEDIA_TYPE` |
| Missing bearer token | Unauthenticated | `401 UNAUTHORIZED` |
| Valid token lacking customer access | Insufficient permission | `403 FORBIDDEN` |
| Same external ID already exists | Business uniqueness conflict | `409 ORDER_CONFLICT` |
| Reused idempotency key, different payload | Retry key conflict | `409 IDEMPOTENCY_KEY_CONFLICT` |
| Body exceeds 16 KiB | Exceeds request size limit | `413 REQUEST_TOO_LARGE` |

Not every system uses `422` for those errors; **this table is an example contract**. What must be tested is the published classification and consistency from gateway to application.

### 6.3. Verify Zero Side Effects on Errors

A rejected `quantity=0` request must create no order, deduct no stock, record no payment charge, and emit no order-created business event.

**You cannot rely solely on not seeing a record one millisecond later.** In asynchronous systems, use test fixtures/outbox/event observers, reasonable wait bounds, and published rollback/compensation semantics. Never claim “no event emitted” if your observation mechanism cannot prove it.

## 7. Testing HTTP Protocol and Content Negotiation

A contract is not just a JSON body. A data-valid request can still be **invalid at the HTTP layer**.

### 7.1. Method, Path, and Media Type

| Case | Required Assertions |
| --- | --- |
| Valid `POST /v1/orders` | Status `201`, `Location` present, schema-valid body |
| Valid `GET /v1/orders/{id}` | Status `200`; zero side effects |
| `PUT` on a `GET`-only path | If server chooses `405 Method Not Allowed`, valid `Allow` header present |
| URI path missing `orderId` | Route matching or error policy handles cleanly, never misrouting resources |
| `Content-Type: application/json` | JSON request parsed and validated |
| `Content-Type: text/plain` sending JSON body | `415` if endpoint disallows that media type |
| `Accept: application/json` | Server returns published JSON representation |
| `Accept: application/xml` on JSON-only API | May return `406 Not Acceptable` if no matching representation per policy |
| `Accept-Encoding: gzip` | If response is gzipped, `Content-Encoding: gzip` and valid decompressed body |

Never treat any `4xx` as equivalent. `405` differs from `404`; `415` differs from `422`; `406` concerns response representation whereas `415` concerns request content. These distinctions drive client fix/retry logic.

### 7.2. Check HTTP Headers by Semantics

`Location` on `201` must point to the newly created resource per contract; do not merely assert it is non-empty and ignore the URL. Verify the URI path is valid, does not point to the wrong host/tenant, and can be fetched via GET if allowed.

`Content-Type` must match the media type, not just any string containing `json`; `application/problem+json` is used for Problem Details. For gzip responses, HTTP stacks may auto-decompress, so tests must know whether they are inspecting compressed wire bytes or decompressed bodies.

`Content-Length` may be absent on streamed responses. When present, it must match the byte length of the **content-encoded message content**, not JavaScript `JSON.stringify(obj).length`. Do not write tests requiring `Content-Length` always to exist unless the contract promises it.

### 7.3. Duplicate Headers and Unrecognized Fields

For critical headers like `Authorization` and `Idempotency-Key`, requests with multiple values or duplicate headers must follow safe gateway/HTTP-stack rules. Some servers or proxies fold values, which is not always safe for credentials/keys. Tests must ensure **gateway and application see the exact same normalized value**, rather than interpreting them differently.

For JSON with **duplicate property names** such as two `quantity` keys in one object, many parsers apply “last value wins,” yet contracts should not rely on that behavior. You can choose a policy rejecting duplicate keys if the parser supports detection. Whichever policy is chosen, test end-to-end so the validator never checks one value while the business layer reads another.

## 8. Testing Authentication and Authorization as Contract Paths

A schema-valid payload without valid credentials **does not become an authorized request**. Auth testing is not solely the security team's job; it is a vital part of the consumer–provider contract.

### 8.1. Identity Partition Table

| Identity/Scenario | Example Contract Expectation |
| --- | --- |
| Missing `Authorization` on bearer-protected operation | `401`, appropriate challenge |
| Bad signature, expired, wrong issuer/audience token | `401`; no data/side effect |
| Valid token lacking order-creation scope | `403`; no order created |
| Valid token with scope yet unauthorized for `customerId` | `403` or `404` per published existence-hiding policy |
| Tenant A token reading tenant B order | No order leaked; status per policy, no timing/field differences leaking existence |
| Token authorized for customer/tenant | Valid request proceeds to validation/business logic |

Never “test” using real production tokens in code or storing tokens in test reports. Test environments need **synthetic identities**, short-lived scoped tokens, and secrets provisioned securely.

### 8.2. Evaluation Order and Error Details

If a request is both **unauthenticated** and **schema-invalid**, do not assume it must return `422`: the server may return `401` first to avoid leaking validation details to unauthenticated callers. Depending on architecture, some HTTP/framing errors may trigger before authentication.

Therefore, tests in the same matrix should **hold conditions constant and vary one variable at a time**:

- Testing `quantity=0` uses an authenticated, authorized token.
- Testing missing token uses a valid payload.
- Testing wrong tenant uses a valid payload and valid token of a different tenant.

Multi-fault tests verify priority policies and leak prevention, **never replacing** single-variable tests that isolate root causes.

### 8.3. Object-Level Authorization Must Be Tested After Resource Creation

A flow:

1. Use tenant A to create `ord_A`.
2. Use token A to GET `ord_A` → `200` schema-valid.
3. Use token B to GET `ord_A` → `403` or `404` per contract; **no content leaked**.
4. Use token B to POST order for customer A → rejected, **no order created**.

Never test authorization merely by swapping `orderId` and asserting “status is 4xx” if the response body still exposes customer names or sensitive headers. Verify **content and observable effects**.

## 9. Testing Idempotency and Retries on the Happy Path

In integrated systems, network timeouts can happen **after the server commits** yet **before the client receives the response**. Callers must be able to retry without duplicating resources.

Example contract for `POST /v1/orders`:

- `Idempotency-Key` is mandatory on create requests.
- Keys belong to a namespace of caller/tenant and operation per policy.
- The server binds the key to a **fingerprint of the logical request**, not raw encoding-dependent text.
- Same key + same logical payload within retention → returns the **stored initial outcome**, e.g., `201`, `Location`, and equivalent JSON body.
- Same key + different payload → `409 IDEMPOTENCY_KEY_CONFLICT` with no extra order created.
- Same key while initial request is still in flight → handled via lock/claim or an “in progress” error per dedicated contract, never running twice.

### 9.1. Retry After Timeout Scenario

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant A as Orders API
    participant D as Database
    C->>A: POST /v1/orders, key K, payload P
    A->>D: Claim K, validate, create order
    D-->>A: Commit order O + outcome for K
    Note over A,C: Response lost due to network timeout
    C->>A: Retry key K, payload P
    A->>D: Lookup result for K
    D-->>A: Original outcome O
    A-->>C: Replay 201 + Location + body of O
```

**Tests must confirm created order count = 1**, not just that both responses share `id`. For outbox/event side effects, confirm no two “order.created” events **are processed as two independent transactions**.

### 9.2. Do Not Confuse with Business Uniqueness

Suppose a client sends a **different key** with the same `externalOrderId`:

- The new idempotency key no longer identifies a retry of the old key.
- Business rules may return `409 ORDER_CONFLICT` to prevent duplicate external IDs within a tenant.
- These are **two independent policies**: keys protect retries; external IDs protect business uniqueness.

Test both to avoid “idempotency passes because a DB unique constraint blocked it,” while key replay actually fails to return the stored outcome.

### 9.3. Concurrent Requests and Races

Two concurrent requests with the same key can hit two different instances. Tests should fire them overlappingly and verify:

- At most one transaction creates an order.
- One caller receives the original outcome; the other receives replay or “in progress” per published policy.
- Key state is not stored only in single-instance memory when multi-node guarantees are required.
- Once the first finishes, retries within retention retrieve the outcome.

Testing races sequentially is insufficient; use barriers or injectable delays in **test environments**, never artificially slowing production.

## 10. Designing Test Data: Clean, Independent, and Reproducible

### 10.1. A “Golden Fixture” Helps, Though It Is Not Enough

Define a factory for valid requests:

```json
{
  "externalOrderId": "shop-1042",
  "customerId": "cus_203",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "note": "Deliver after 18:00"
}
```

When testing a constraint, **clone the fixture and alter only one value**:

```text
validOrder()
  -> set items[0].quantity = 0
  -> expect 422 VALIDATION_FAILED
  -> expect /items/0/quantity reported
  -> expect no order persisted
```

Changing quantity, token, and SKU at the same time prevents knowing which condition is actually being tested.

### 10.2. Partition Test Data by Scope

A test environment should provide:

- Tenants A and B, each with dedicated customers.
- Catalog items `SKU-ABC123` and `SKU-DEF456` with fixed prices; additional SKUs seeded for maxItems.
- A pattern-valid yet **nonexistent** SKU.
- One created order, plus an order in a state disallowing certain actions (if testing state transitions).
- Tokens with full scopes, missing scopes, expired, and wrong audience.
- An unused idempotency key, a committed key, and an in-progress key.

Never reuse one immutable shared ID across tests running in parallel. Generate per-test/run namespaces and **clean up resources after tests**, or use isolated database transactions/schemas per case.

### 10.3. Keep Time and Randomness Controllable

`createdAt` is server-generated, so assert:

- Valid RFC 3339 date-time representing the expected instant.
- Falls within a reasonable observation window per test clock, instead of comparing to a hardcoded string.
- If using a fake clock in tests, exact values can be asserted.

Do not assert ID equals `ord_1042` when the real allocator produces nondeterministic IDs. Check regex/prefix if **ID format is contracted**; if opaque, assert non-empty and reuse from response.

### 10.4. Negative Fixtures Must Not Corrupt Subsequent Tests

Conflict/duplicate/timeout tests need cleanup and uniqueness scoping. If an invalid request accidentally creates an order, the test should not fail and leave that order behind to trigger `409` in the next case. Design isolation and teardown so **one test's failure never masks or breaks another**.

## 11. Multi-Dimensional Fields: Choosing Practical Test Combinations

Every field has dimensions: present/missing, null, type, length/range, permissions, cross-field relations, resource state, concurrency. Running **every combination of every field** causes combinatorial explosion.

### 11.1. Pragmatic Strategy

1. **Base valid request** per operation.
2. **One invalid variable at a time** to pinpoint validation.
3. **Boundaries** just below/at/above every key limit.
4. **Pairwise/interaction tests** for risky pairs: auth × tenant, idempotency key × payload, SKU × quantity, media type × encoding.
5. **State/concurrency tests** for states and resource contention.
6. **Mutation/negative controls** ensuring tests actually catch bugs.
7. **Consumer-specific tests** for fields and error codes each partner depends on.

Do not treat pairwise as proof every combination was checked; 3–4-way bugs or security invariants still need risk-selected tests.

### 11.2. Small Interaction Matrix Example

| Identity | Request Shape | Idempotency | Goal |
| --- | --- | --- | --- |
| Authorized tenant A | Valid | New key | Happy path |
| Authorized tenant A | Valid | Replay same key | No duplicates |
| Authorized tenant A | Different payload | Reuse key | `409`, no extra order |
| Authorized tenant A | Quantity 0 | New key | `422`, no side effect |
| Missing token | Valid | New key | `401`, no schema/data leak |
| Tenant B token | Valid yet customer A | New key | No cross-tenant order created |
| Token missing scope | Valid | New key | `403` per policy |

A test matrix should **link to requirement IDs**, so when schemas or authorization change, affected cases are easy to locate.

## 12. Good Assertions: Do Not Compare Only HTTP Status

### 12.1. Protocol Layer

```text
assert status === 201
assert content-type matches application/json
assert Location is a valid resource reference
assert error responses have the declared media type
```

### 12.2. Schema Layer

```text
assert body.id is a non-empty string
assert body.status is an allowed enum
assert body.items is an array of valid items
assert body.total.amount is a decimal string
assert body.total.currency === "VND"
assert body.createdAt is a valid RFC 3339 instant
assert no forbidden/internal fields are exposed
```

### 12.3. Business Layer

```text
assert expected total == 697000 VND using catalog fixture
assert persisted order belongs to authenticated tenant
assert created order is readable through Location
assert invalid request did not create order, charge or event
assert retry same key did not duplicate the operation
```

### 12.4. Error Layer

```text
assert status === 422 for schema-invalid JSON under this contract
assert content-type === application/problem+json
assert body.type identifies validation error
assert body.code === "VALIDATION_FAILED"
assert body.errors includes path "/items/0/quantity"
assert no PII, token, stack trace or internals leaked
```

If an API supports multiple languages, do not assert `title`/`detail` verbatim unless the localization contract mandates fixed strings. If the schema permits optional fields, do not turn tests into a new requirement asserting a field is **always present** merely because one fixture has it.

### 12.5. Watch Floating-Point Arithmetic

Never sum money with floating-point math before formatting strings when the schema uses decimal strings. With VND and integer unit prices in the example, use integer arithmetic or an exact decimal library, then format as `"697000.00"` per API rules.

If the API supports multiple currencies/scales or tax rounding, tests need per-case fixtures and business rules. Do not infer “every amount has two decimal places” if the real contract makes no such promise.

## 13. Sample HTTP Client Test Suite

The TypeScript example below uses Node.js `node:test` and `node:assert/strict`, plus `fetch` available in compatible Node.js runtimes. It is a **test design template** requiring its own test environment, tokens, and fixtures; no executed test results are claimed here.

### 13.1. Helpers: Sending Requests and Reading Bodies

```typescript
import { test } from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";

const baseUrl = process.env.TEST_API_BASE_URL;
const accessToken = process.env.TEST_ACCESS_TOKEN;

if (!baseUrl || !accessToken) {
  throw new Error("Requires dedicated TEST_API_BASE_URL and TEST_ACCESS_TOKEN for testing");
}

type OrderCreate = {
  externalOrderId: string;
  customerId: string;
  items: Array<{ sku: string; quantity: number }>;
  note?: string | null;
};

function validOrder(): OrderCreate {
  return {
    externalOrderId: "test-" + randomUUID(),
    customerId: "cus_203", // customer managed by test fixture
    items: [
      { sku: "SKU-ABC123", quantity: 2 },
      { sku: "SKU-DEF456", quantity: 1 }
    ],
    note: "Deliver after 18:00"
  };
}

async function createOrder(
  payload: unknown,
  key: string = randomUUID()
): Promise<Response> {
  return fetch(new URL("/v1/orders", baseUrl), {
    method: "POST",
    headers: {
      Authorization: "Bearer " + accessToken,
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": key
    },
    body: JSON.stringify(payload),
    redirect: "manual"
  });
}
```

**Isolation note:** the example uses an authorized `cus_203` test fixture; the test environment must have a fixed catalog. Never run these order-creation requests on production. The sample illustrates **test organization**, lacking full teardown.

### 13.2. Happy Path: Checking Status, Basic Schema, and GET via Location

```typescript
test("Valid POST creates right order and can be fetched via GET", async () => {
  const input = validOrder();
  const response = await createOrder(input);

  assert.equal(response.status, 201);
  assert.match(
    response.headers.get("content-type") ?? "",
    /^application\/json(?:\s*;|$)/i
  );

  const location = response.headers.get("location");
  assert.ok(location, "201 must include Location per example contract");

  const order = await response.json();
  assert.equal(typeof order.id, "string");
  assert.equal(order.externalOrderId, input.externalOrderId);
  assert.equal(order.status, "created");
  assert.equal(order.total.amount, "697000.00");
  assert.equal(order.total.currency, "VND");
  assert.ok(!("internalCost" in order));

  const readUrl = new URL(location, baseUrl);
  assert.equal(readUrl.origin, new URL(baseUrl).origin);
  const read = await fetch(readUrl, {
    headers: { Authorization: "Bearer " + accessToken }
  });

  assert.equal(read.status, 200);
  const stored = await read.json();
  assert.equal(stored.id, order.id);
  assert.equal(stored.externalOrderId, input.externalOrderId);
});
```

This code **does not replace validating the entire response against JSON Schema**; it highlights a few business-valuable assertions. Also, `location` may be a relative reference or absolute URI per contract. Checking `origin` prevents the test client from accidentally following a URL to a host outside the test environment.

### 13.3. Boundary Test: quantity 0 Must Be Rejected

```typescript
test("quantity=0 returns structured validation error", async () => {
  const input = validOrder();
  input.items[0].quantity = 0;
  const response = await createOrder(input);

  assert.equal(response.status, 422);
  assert.match(
    response.headers.get("content-type") ?? "",
    /^application\/problem\+json(?:\s*;|$)/i
  );

  const problem = await response.json();
  assert.equal(problem.status, 422);
  assert.equal(problem.code, "VALIDATION_FAILED");
  assert.ok(
    problem.errors.some(
      (error: { path?: string }) => error.path === "/items/0/quantity"
    )
  );
  // In a full integration test: verify database/outbox have NO side effects.
});
```

### 13.4. Idempotency: Retrying with Same Key Creates No New Order

```typescript
test("retry POST with same key/payload returns same outcome", async () => {
  const input = validOrder();
  const key = randomUUID();

  const first = await createOrder(input, key);
  const second = await createOrder(input, key);

  assert.equal(first.status, 201);
  assert.equal(second.status, 201); // replay policy of the example
  const [a, b] = await Promise.all([first.json(), second.json()]);

  assert.equal(a.id, b.id);
  assert.equal(a.externalOrderId, b.externalOrderId);
  assert.equal(
    first.headers.get("location"),
    second.headers.get("location")
  );
  // Verify actual order/business event count == 1 using a test fixture.
});
```

### 13.5. Limitations of the Example Suite

- Tokens/URLs/seed data must belong to the **test environment** with proper permissions.
- `Location` paths must be checked per redirect/host policy; never trust unexpected URLs.
- `createOrder()` generates a fresh idempotency key unless passed one; retry tests **must explicitly pass the same key**.
- The happy-path sample does not prove **total created orders**, requiring database/outbox or test-admin API assertions.
- The samples do not yet cover full schema checks, cleanup, timeouts, concurrency, negative authorization, or every boundary case. Later sections provide the comprehensive matrix.

Never mistake these minimally asserted snippets for a “complete production test suite.”

## 14. OpenAPI 3.1: Turning Rules into Test Data

An OpenAPI document shows teams **method/path, headers, request body schemas, response schemas, HTTP statuses, and security requirements**. It serves as a source to generate part of the test suite, though it cannot cover all business invariants.

Condensed yet fully structured specification for the example:

```yaml
openapi: 3.1.0
info:
  title: Orders Contract Testing Example
  version: "1.0.0"
  description: Sample contract for testing happy paths and error paths.
servers:
  - url: https://api.orders.example
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      description: >
        Requires Idempotency-Key for each logical create operation.
        Product prices are looked up by the server; same key and payload
        may replay the prior outcome within the key retention window.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 16
            maxLength: 128
            pattern: '^[\x21-\x7E]+$'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      security:
        - ordersOAuth: [orders:write]
      responses:
        "201":
          description: Order created
          headers:
            Location:
              required: true
              description: URI reference of the new order
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "400":
          $ref: "#/components/responses/BadRequest"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "409":
          $ref: "#/components/responses/Conflict"
        "413":
          $ref: "#/components/responses/TooLarge"
        "415":
          $ref: "#/components/responses/UnsupportedMediaType"
        "422":
          $ref: "#/components/responses/ValidationError"
        "429":
          $ref: "#/components/responses/RateLimited"
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read an order per permissions
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string, minLength: 1}
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200":
          description: Returns order within permitted scope
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "404":
          $ref: "#/components/responses/NotFound"
        "429":
          $ref: "#/components/responses/RateLimited"
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.orders.example/oauth2/token
          scopes:
            orders:read: Read authorized orders in tenant
            orders:write: Create authorized orders in tenant
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          pattern: '^SKU-[A-Z0-9]{3,12}$'
        quantity:
          type: integer
          minimum: 1
          maximum: 100
      additionalProperties: false
    CreateOrderRequest:
      type: object
      required: [externalOrderId, customerId, items]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 64
          pattern: '^[A-Za-z0-9_-]{1,64}$'
        customerId: {type: string, minLength: 1}
        items:
          type: array
          minItems: 1
          maxItems: 20
          items:
            $ref: "#/components/schemas/OrderItem"
        note:
          type: [string, "null"]
          maxLength: 200
      additionalProperties: false
    Money:
      type: object
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^(0|[1-9][0-9]*)\.[0-9]{2}$'
        currency: {type: string, enum: [VND]}
      additionalProperties: false
    OrderResponse:
      type: object
      required: [id, externalOrderId, status, items, total, createdAt]
      properties:
        id: {type: string, minLength: 1}
        externalOrderId: {type: string}
        status:
          type: string
          enum: [created, confirmed, cancelled]
        items:
          type: array
          items:
            $ref: "#/components/schemas/OrderItem"
        total:
          $ref: "#/components/schemas/Money"
        createdAt: {type: string, format: date-time}
      additionalProperties: false
    Problem:
      type: object
      properties:
        type: {type: string, format: uri}
        title: {type: string}
        status: {type: integer, minimum: 100, maximum: 599}
        detail: {type: string}
        code: {type: string}
        errors:
          type: array
          items:
            type: object
            properties:
              path: {type: string}
              code: {type: string}
              message: {type: string}
      additionalProperties: true
  responses:
    BadRequest:
      description: Malformed request syntax or input parameters
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    Unauthorized:
      description: Missing or invalid authentication credentials
      headers:
        WWW-Authenticate:
          description: HTTP authentication challenge
          schema: {type: string}
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    Forbidden:
      description: Not authorized to execute or read resource
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    NotFound:
      description: Resource not found within permitted scope
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    Conflict:
      description: Uniqueness or idempotency key conflict
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    TooLarge:
      description: Request content exceeds limit
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    UnsupportedMediaType:
      description: Request Content-Type not supported
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    ValidationError:
      description: Syntactically valid data failing schema/business rules
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    RateLimited:
      description: Rate limit or quota exceeded
      headers:
        Retry-After:
          description: Wait guidance when policy can provide it
          schema: {type: string}
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
```

### 14.1. What Does OpenAPI Tell Us, and What Does It Not?

From the spec you can generate or check:

- `required`, `type`, `minItems/maxItems`, `minimum/maximum`, `pattern`, `maxLength`.
- Statuses and media types declared per operation.
- `Location` on `201` per example; OAuth token with per-operation scopes.
- Error responses sharing the Problem Details schema.
- `additionalProperties: false` rejecting unknown fields.

Yet this OpenAPI spec **does not express or enforce on its own**:

- Whether an SKU must exist in the catalog.
- That SKUs cannot repeat by **SKU code** (unlike `uniqueItems` comparing whole objects).
- At which point in time totals are priced from the catalog.
- Which tenant owns a resource and whether the caller is authorized.
- How retries, idempotency key storage, fingerprinting, retention, and concurrency work.
- The 16 KiB decoded request body limit and how middleware returns `413`.
- Specific error `code` values and consistency between gateway and backend.

These requirements need **supplementary contract descriptions and behavioral tests**, never assuming “the validator handles it automatically” merely because OpenAPI exists.

### 14.2. Examples Must Not Be Used to Infer Coverage

A response example containing `note` or two `items` does not prove the server accepts `note=null` or up to 20 items. Test designers must take **all constraints**, including boundary conditions and out-of-schema rules, and build corresponding test classes.

### 14.3. When Schema and Runtime Diverge

If OpenAPI specifies `quantity.minimum=1` yet runtime accepts `quantity=0` and creates an order, **runtime violates the contract**. If the server was fixed to block it while docs still say min=0, **the spec disagrees with the real API**. Both require remediation: tests must verify published commitments and propose versioned contract or implementation fixes.

## 15. Comprehensive Risk-Based Test Matrix

The cases below span **happy paths, valid boundaries, invalid inputs, protocol, permissions, and reliability**. Use seeded test data and never reuse keys/IDs carelessly across runs.

### 15.1. Happy Paths and Response Contract Group

| ID | Input/Circumstance | Expected Result |
| --- | --- | --- |
| CT-01 | Valid POST with 2 SKUs, fresh key, authorized token | `201`, `Location`, schema-valid response, total 697000 VND |
| CT-02 | GET newly created order with authorized token | `200`, matching `id`/`externalOrderId`, all required fields |
| CT-03 | POST with 1 item quantity=1 | `201` and one order, total matching fixture |
| CT-04 | POST with `note` omitted | `201`, proper optional semantics |
| CT-05 | POST with `note=null` | `201`, null not mistaken for missing required |
| CT-06 | POST with `note=""` | `201` if rules allow empty string as in example |
| CT-07 | POST with Vietnamese/emoji `note` within maxLength | `201`, no UTF-8 errors or character loss |
| CT-08 | POST 20 distinct valid SKUs | `201` or business success when fixture seeds catalog |
| CT-09 | GET order belonging to caller's tenant | `200`, no internal/unauthorized PII fields exposed |
| CT-10 | Create two distinct orders, distinct keys | Two separate orders per business inputs |
| CT-11 | POST same key and payload after commit | Returns original outcome per replay policy, no extra order |
| CT-12 | GET response after SDK deserialize/serialize | Prices, statuses, timestamps retain exact meaning |

### 15.2. Boundary and Equivalence Class Group

| ID | Data | Expected Result |
| --- | --- | --- |
| CT-13 | `items=[]` | `422 VALIDATION_FAILED`, no order created |
| CT-14 | `items` has 1 element | Succeeds if other fields valid |
| CT-15 | `items` has 19 elements | Succeeds if catalog/permissions valid |
| CT-16 | `items` has 20 elements | Succeeds at max |
| CT-17 | `items` has 21 elements | `422`, reports maxItems error |
| CT-18 | `quantity=0` | `422`, points to exact field path |
| CT-19 | `quantity=1` | Succeeds at min |
| CT-20 | `quantity=2` | Succeeds just above min |
| CT-21 | `quantity=99` | Succeeds just below max |
| CT-22 | `quantity=100` | Succeeds at max |
| CT-23 | `quantity=101` | `422`, no order persisted |
| CT-24 | `quantity=-1` | `422`, never silently clamped to 1 |
| CT-25 | `quantity=1.5` | `422` for integer type |
| CT-26 | `quantity="1"` | `422`, no string-to-number coercion unless contracted |
| CT-27 | `externalOrderId=""` | `422` per minLength |
| CT-28 | `externalOrderId` 1 valid charset character | Succeeds if unique |
| CT-29 | `externalOrderId` 64 valid charset characters | Succeeds at max |
| CT-30 | `externalOrderId` 65 characters | `422` |
| CT-31 | `externalOrderId` with emoji/space | `422` per pattern |
| CT-32 | SKU with 3 uppercase suffix chars | Succeeds if SKU seeded |
| CT-33 | SKU with 12 uppercase suffix chars | Succeeds if SKU seeded |
| CT-34 | SKU with 2 suffix chars | `422` per pattern |
| CT-35 | SKU with 13 suffix chars | `422` per pattern |
| CT-36 | Lowercase SKU or wrong prefix | `422` per pattern |
| CT-37 | `note` with exactly 200 Unicode code points | Valid under maxLength; byte limit tested separately |
| CT-38 | `note` with 201 Unicode code points | `422` per maxLength |
| CT-39 | Decoded body right at 16 KiB threshold if schema-reachable | Accepted by byte limit, remaining validation applies |
| CT-40 | Decoded body exceeds 16 KiB | `413` per policy, no unbounded memory usage |

### 15.3. Invalid Requests, Protocol, and Business Validation Group

| ID | Data/Circumstance | Expected Result |
| --- | --- | --- |
| CT-41 | Truncated or malformed JSON body | `400 MALFORMED_JSON` |
| CT-42 | `items` missing | `422 VALIDATION_FAILED`, matching field path |
| CT-43 | `items=null` | `422` per type |
| CT-44 | `items` is object instead of array | `422` per type |
| CT-45 | `quantity` missing | `422` per required |
| CT-46 | `quantity=null`/boolean | `422` per type |
| CT-47 | `customerId` missing | `422` per required |
| CT-48 | `customerId=""` | `422` per minLength |
| CT-49 | Unknown field `"internalPrice"` in request | `422` due to closed schema; never used in pricing |
| CT-50 | Two items with same SKU and different quantities | `422 DUPLICATE_SKU`, not auto-merged unless contracted |
| CT-51 | Pattern-valid SKU missing from catalog | `422 UNKNOWN_SKU` |
| CT-52 | Duplicate `externalOrderId` in tenant with new key | `409 ORDER_CONFLICT` |
| CT-53 | Reuse same idempotency key with different payload | `409 IDEMPOTENCY_KEY_CONFLICT` |
| CT-54 | Missing `Idempotency-Key` | `400 INVALID_REQUEST`, never silently creates order |
| CT-55 | Key length 15/129 characters | `400 INVALID_REQUEST` per example header-validation policy |
| CT-56 | `Content-Type: text/plain` when API accepts only JSON | `415 UNSUPPORTED_MEDIA_TYPE` |
| CT-57 | `Accept: application/xml` when unsupported | `406` if server enforces strict content negotiation |
| CT-58 | Unsupported method on valid URI | `405` with `Allow` if route policy uses `405` |
| CT-59 | Duplicate JSON key/sensitive header | Handled per clear policy; no validator/business mismatch |
| CT-60 | Small compressed body expanding past limit if content coding supported | Bounded in decompression pipeline |

### 15.4. Security, Retry, and Operational Group

| ID | Circumstance | Expected Result |
| --- | --- | --- |
| CT-61 | Valid request without bearer token | `401`, appropriate challenge, no order created |
| CT-62 | Expired token or wrong audience | `401`, no token details leaked |
| CT-63 | Valid token lacking `orders:write` | `403`, no order created |
| CT-64 | Tenant B token creates order for tenant A customer | Rejected per policy, no cross-tenant side effect |
| CT-65 | Tenant B token reads tenant A order | Order not disclosed, status/body per policy |
| CT-66 | Retry same key after timeout when first attempt committed | Returns original outcome, one order and one logical side effect |
| CT-67 | Two concurrent POSTs with same key and payload | Does not create two orders; outcome/retry matches concurrency policy |
| CT-68 | Two POSTs same `externalOrderId` yet different keys | Business uniqueness enforces conflict, no duplicates |
| CT-69 | `429` rate limit | Appropriate error/code; `Retry-After` if policy provides it |
| CT-70 | Gateway returns `401` differing from backend schema | Contract test through gateway catches drift |
| CT-71 | API returns `422` yet database contains order | Side-effect test fails |
| CT-72 | API returns `201` yet lacks `Location` | Header test fails |
| CT-73 | API returns `201` yet `total.amount` is number | Response schema test fails |
| CT-74 | Server returns `200` instead of `201` for POST | Status test fails despite valid body |
| CT-75 | Response contains `internalCost` or access token | Contract/security test fails |
| CT-76 | Tightening constraint from max 20 to max 10 within v1 | Compatibility test detects previously valid inputs rejected |
| CT-77 | Old consumer parses new response with unknown enum | Detects breakage or safe fallback per contract |
| CT-78 | GET after POST under published eventual consistency | Test respects freshness/visibility bounds, not assuming strong read-after-write |

**Each row is a test idea to concretize**, not a ready-to-run assertion. Conditional cases like `406`, `405`, concurrency, encoding, and consistency must be configured per the **real contract** rather than forcing every API to copy the example.

### 15.5. Do Not Equate Test Count with Coverage

Having 78 rows proves nothing if:

- 40 tests use the exact same fixture when a field needs Unicode/boundary values.
- Tests assert only `status >= 400`.
- Cross-tenant permission and side-effect tests are missing.
- Mock servers always return doc responses and never hit the real backend.
- Tests are skipped due to flakiness and never run in CI.

Good coverage means **key requirements have the right tests, bugs are caught, and failure signals are trustworthy**.

## 16. Provider and Consumer Contract Tests

### 16.1. What Does the Provider Check?

The provider is responsible for published commitments:

- Every valid request in the supported contract is processed per semantics.
- Invalid requests are rejected with published errors.
- Real responses match schemas, statuses, and headers.
- Error responses leak no PII/secrets and use stable codes.
- Retries/concurrency do not break uniqueness, idempotency, or consistency.
- Security is enforced properly at both gateway and backend.

The provider contract suite must run against **a real built/deployed server**, not just validate a standalone JSON file.

### 16.2. What Does the Consumer Need?

An accounting partner may depend on:

- `201` and `Location` to obtain the order ID.
- `total.amount` as a decimal string, `currency=VND`.
- `409 IDEMPOTENCY_KEY_CONFLICT` to halt retries and open reconciliation.
- `429` with `Retry-After` for bounded backoff.

Consumer-driven contracts describe **interactions and expectations consumers truly rely on**, showing the provider which changes would break integrations. Yet individual contracts rarely cover every rule a provider publishes; providers still need comprehensive schema, security, and negative tests.

### 16.3. Compatibility Across Versions

A change can make new tests green while breaking old clients—for example, changing `total.amount` from string to number or tightening `items.maxItems` from 20 to 10 in v1.

CI should diff **old vs. new OpenAPI**, classify breaking candidates, run **consumer contracts for still-supported versions**, and test historical payloads. Never “fix tests to go green” by deleting cases representing committed contracts without a migration plan.

## 17. Property-Based and Fuzz Testing: Controlled Boundary Expansion

Manual examples `quantity=0`, `quantity=1`, `quantity=100`, `quantity=101` are essential, yet can still miss odd Unicode strings, huge numbers, nested structures, or multi-field interactions. **Property-based testing** generates many rule-compliant inputs, while fuzz testing probes malformed data. They complement contract-designed tests rather than replacing reading and understanding the specification.

### 17.1. Generating Valid Data and Checking Invariants

Example:

```text
Generator validCreateOrder:
  externalOrderId = ASCII allowed charset, length 1..64, unique per run
  customerId      = seeded customer belonging to caller
  items           = 1..20 distinct catalog SKUs
  quantity        = integer 1..100
  note            = missing / null / Unicode string 0..200 code points
  idempotencyKey  = fresh key, length 16..128

Property:
  every input validly generated per schema + business fixtures
  -> POST returns outcome per contract (e.g., 201)
  -> response matches schema
  -> total matches catalog and quantities
  -> exactly one order created
```

For the property “every valid input is accepted” to hold, the generator must respect **business constraints**: never generating out-of-stock SKUs, unauthorized customers, or existing external IDs. If the environment has shifting stock/quotas, the generator must control them.

### 17.2. Generating Invalid Data Along One Rule

```text
Generator invalidQuantity:
  build validCreateOrder()
  replace quantity with a value from classes:
    n < 1, n > 100, null, string, boolean, fractional number

Property:
  POST rejects per validation contract
  and causes zero order-creation side effects
```

The crux is **keeping all other fields valid**. If the generator simultaneously produces an unauthorized customer, the server might return `403` instead of `422` and the property test stops testing quantity.

### 17.3. Shrinking Turns Random Failures into Fixed Cases

When a generator finds a failure—say 20 items with a combining emoji, two duplicate SKUs, and a near-boundary quantity—it should **shrink the input** to a minimal reproducible case:

```json
{
  "externalOrderId": "a",
  "customerId": "cus_203",
  "items": [{"sku": "SKU-ABC123", "quantity": 101}]
}
```

Then save the **seed, generator version, minimal input, server build, and expected behavior** as a permanent regression test, rather than merely recording “fuzzing failed once” with no way to reproduce.

### 17.4. Fuzzing HTTP/Parsers in Isolation

Useful cases include:

- Truncated JSON, deep nesting, duplicate keys, unexpected types.
- Boundary-invalid UTF-8/Unicode, unusual escaping.
- Malformed, oversized, or duplicate headers; wrong content encodings.
- Compressed bodies expanding into huge payloads, requiring byte and CPU caps.
- Unusually percent-encoded URIs/queries.
- Item or field counts exceeding budgets.

Run in **authorized environments with resource limits**; never run uncontrolled load fuzzing against production or third-party services. The goal is verifying the system **rejects safely**, creates no side effects, does not crash/hang, and leaks no data.

### 17.5. Mutation Testing Checks Assertion Quality

One way to evaluate a test suite is deliberately introducing mutations in a test environment:

- Remove `minItems` check.
- Change `quantity.minimum` from 1 to 0.
- Change `201` to `200`.
- Omit `Location`.
- Change `total.amount` from string to number.
- Drop tenant check when reading an order.

If the suite stays green, **tests are missing or assertions are too weak**. Mutation testing measures a suite's **fault-detection power**; keep mutations confined to test environments and never release mutants.

## 18. Where Should Tests Run in the Pipeline?

Not every test needs a real database or real gateway. Sensible layering provides fast feedback while still gathering end-to-end integration evidence.

```mermaid
flowchart LR
    C["Contract source<br/>OpenAPI + business rules"]
    L["Lint / schema diff<br/>resolve refs + examples"]
    U["Unit & validator tests<br/>boundary partitions"]
    P["Provider tests<br/>HTTP + persistence fixture"]
    G["Gateway tests<br/>auth, headers, limits"]
    D["Consumer contracts<br/>SDK + expected interactions"]
    E["Targeted E2E / concurrency<br/>read-after-write, retries"]
    R["Release gate + report"]
    C --> L --> U --> P --> G --> D --> E --> R
```

The diagram shows a suggested **control flow**; in real CI, many steps run in parallel, and not every commit requires all consumer E2Es.

### 18.1. Level 1 — Static Specification Checks

- Parse OpenAPI, verify `$ref` and Schema Object structure.
- Confirm response statuses/media types and security requirements are defined.
- Validate request/response examples.
- Diff old/new schema versions to spot breaking candidates.
- Check error code conventions, naming, idempotency, and limit docs.

**Benefit:** fast, catches documentation flaws. **Limitation:** does not guarantee server runtime compliance.

### 18.2. Level 2 — Unit/Validation Tests

- `minLength`, `maxItems`, `minimum`, `pattern` constraints.
- Unicode/decimal/timestamp normalization.
- Business validators for duplicate SKUs, totals, states.
- Mapping validation failures to stable error codes.

**Benefit:** fast, isolated. **Limitation:** does not test HTTP gateway, headers, or transactions.

### 18.3. Level 3 — Provider Contract/Integration Tests

- Send real HTTP to a test server.
- Verify status, headers, media type, and body against OpenAPI.
- Seed fixed database/catalog data, verify order/outbox side effects.
- Idempotency retries and negative requests.

**Benefit:** detects implementation drift. **Limitation:** may miss real gateway/CDN policies.

### 18.4. Level 4 — Gateway, Security, and Distributed Behavior

- Send requests through the same ingress/gateway consumers use.
- Test missing/invalid tokens, missing scopes, cross-tenant.
- Test body/header limits, content negotiation, gateway `401`/`429`.
- Test concurrent same-key requests across multiple instances if required by architecture.
- Test timeouts/connection resets in a controlled fault-injection test environment.

**Benefit:** catches bugs at system boundaries. **Limitation:** heavier setup and prone to slowness/flakiness if environment is unstable.

### 18.5. Level 5 — Consumer Contracts and Release Compatibility

- Run consumer compatibility tests against the new provider build.
- Ensure supported SDKs do not misparse fields/enums/statuses.
- Verify v1→v2 migration against historical data as planned.
- Distinguish fixture, infrastructure, and contract failures for proper response.

A system may choose a different pipeline depending on scale. What must hold is that **every critical contract requirement has an authoritative test layer verifying it**, and **realistic test paths run before release**.

## 19. Pitfalls Causing False Passes or False Failures

### 19.1. Testing Only Status Without Body

Wrong:

```typescript
assert.ok(response.status < 500);
```

A `400`, `403`, or `422` passes this check even when the happy path needs `201`. Even `assert.equal(status, 201)` fails to check `Location`, schema, or side effects.

Instead: assert **exact status**, media type, key headers, schema, business values, and state.

### 19.2. Hardcoding Dynamic IDs and Timestamps

Asserting `id === "ord_1042"` breaks when fresh IDs are generated properly. Asserting `createdAt === "2026-11-27T10:00:00Z"` fails under a real clock.

Instead: assert formats/relationships, or use a **fake clock and deterministic ID generator** when exact values are genuinely needed.

### 19.3. Missing the Target Due to Multi-Fault Requests

Testing `quantity=0` with an expired token → server returns `401`. An assertion for “any 4xx” passes, yet the quantity validator was never reached.

Instead: use a validly authorized identity and valid fixture, changing one field.

### 19.4. Testing Only a Schema-Compliant Mock Server

A mock provider returns `201` and a schema-valid body, while the real server returns `200` or fails idempotency. Mocks help consumer development, yet require **provider verification** and real runtime testing.

### 19.5. Test Data Drifting Over Time

SKUs go out of stock, customers get deleted, tokens expire, feature flags flip. Tests fail for non-contract reasons, leading teams to ignore tests.

Instead: seed isolated data, manage test token lifecycles, control clocks, and log states/fixtures **without secrets**.

### 19.6. Tests Not Protecting Transaction Boundaries

The server creates an order before validating `quantity`, emitting `422` after committing the order or event. Status+schema tests pass while unwanted side effects happened.

Instead: validate before commit, use proper transaction/outbox design, and assert record/event counts and post-error state.

### 19.7. Full-Body `assert.deepEqual` Beyond Contract Requirements

A validly added optional field breaks deep equality and creates pressure “never to evolve the API.” Conversely, asserting only a couple of fields can miss schema breakages.

Instead: run **schema validation for the entire response** plus exact assertions on fields/semantics consumers depend on; verify unknown fields per the contract's open/closed policy.

### 19.8. Comparing Error Messages Verbatim

Translating `detail` from Vietnamese to English breaks tests even though `type`, `code`, and status are unchanged. Unless the contract promises fixed wording, test stable codes and payload shapes.

### 19.9. Checking Performance with Unprofiled Thresholds

Asserting `response < 100 ms` on shared CI runners flakes constantly. If latency is required, specify dataset, concurrency, percentile/window, and environment; **performance tests** are separate and should not make functional contract suites depend on unbounded scheduler noise.

### 19.10. Lacking Negative Controls

A suite that stays green even if the provider drops `Location` or stops blocking cross-tenant reads **offers no protection**. Mutation tests, intentionally broken fixtures, and assertion reviews verify whether the suite catches real defects.

## 20. Given–When–Then Acceptance Criteria

These criteria apply to the sample contract in Section 2; for other projects, replace URIs/statuses/rules with the approved contract.

```text
AC-CT-01 — Order creation happy path
Given fixed catalog: SKU-ABC123=299000 VND and SKU-DEF456=99000 VND
And   caller is authenticated, authorized for customer, and has orders:write
When  caller POSTs order for 2 x SKU-ABC123 and 1 x SKU-DEF456 with new key
Then  status is 201 Created
And   Content-Type is application/json
And   Location points to the new order
And   response has total.amount="697000.00" and currency="VND"
And   exactly one order commits, with no internal fields leaked

AC-CT-02 — Valid min and max boundary data
Given remaining request is valid and catalog contains corresponding SKUs
When  quantity is 1 and 100 respectively
Then  each request follows the success flow
And   total amount and quantity are persisted accurately
And   no automatic clamping or numeric type conversion occurs

AC-CT-03 — Data just outside boundaries is blocked
Given caller is authenticated and authorized
When  quantity is 0 or 101 in two independent requests
Then  each response has status 422 and code VALIDATION_FAILED
And   error identifies field /items/0/quantity
And   no order or order-created business event is produced

AC-CT-04 — Distinguish missing/null/empty per schema
Given note is optional, nullable, and strings may be 0..200 code points
When  caller sends note missing, note=null, and note="" in three requests
Then  all three pass schema validation
And   responses and storage follow published business semantics
And   other required fields remain mandatory

AC-CT-05 — Invalid JSON request
Given authorized caller sends syntactically invalid JSON body
When  POST executes
Then  server returns 400 and code MALFORMED_JSON
And   Problem Details body leaks no stack trace/token
And   no order-creation side effects occur

AC-CT-06 — Right media type and body limit
Given API accepts only application/json and max decoded body 16 KiB
When  client sends text/plain or decoded body exceeding limit
Then  response is 415 or 413 respectively per root cause
And   server does not read/decompress uncontrollably
And   no order is created from invalid requests

AC-CT-07 — Retry after timeout
Given initial attempt with key K and payload P committed order O
And   client received no response due to network timeout
When  client retries exact key K and payload P within retention window
Then  API returns O's outcome per replay policy
And   no new order is committed
And   no duplicate logical side effect occurs

AC-CT-08 — Misused idempotency key
Given key K is already bound to successful payload P
When  caller sends same key K with payload Q having a different fingerprint
Then  API returns 409 IDEMPOTENCY_KEY_CONFLICT
And   no order is created or altered by request Q
And   original outcome for K is preserved per policy

AC-CT-09 — Tenant-level authorization
Given tenant A has order O and tenant B has valid credentials
When  tenant B reads O or creates an order for tenant A's customer
Then  API denies or hides the resource per published policy
And   leaks no tenant A data
And   causes no cross-tenant writes

AC-CT-10 — Stable response schema
Given OrderResponse contract specifies total.amount as string
When  provider returns 201 or 200 for an order
Then  body passes the published JSON Schema
And   amount does not change to a JSON number
And   required fields, status enum, and createdAt format match

AC-CT-11 — Data size and Unicode boundaries
Given note allows up to 200 Unicode code points
When  note has exactly 200 code points and total body stays within 16 KiB
Then  request is valid at the note.maxLength layer
When  note has 201 code points
Then  request is rejected by validation rules per contract

AC-CT-12 — Releases must not break legacy consumers
Given v1 remains supported and consumers rely on v1 response schemas
When  provider modifies schemas/validation in a new release
Then  contract diff flags risky changes
And   v1 provider and consumer contract tests still pass
And   any breaking change has an approved version/migration
```

## 21. Scenario Exercises and Solutions

### Scenario A — “POST returning 201 is enough”

The test author asserts only `response.status === 201` and concludes order creation succeeded.

**Solution:** Verify `Location`, body schema, ID/status, catalog-calculated total, GET via Location, and exactly one side effect. A `201` where the order does not exist or total is wrong still violates the contract.

### Scenario B — “Quantity 0 rejected, all boundaries are fine”

The team has one test `quantity=0` → `422`, never testing `1`, `100`, or `101`.

**Solution:** Apply boundary value analysis: 0 invalid, 1 valid, 2 valid, 99 valid, 100 valid, 101 invalid; add wrong type/null/missing. One out-of-range test does not prove upper or min thresholds work.

### Scenario C — “Any 4xx means invalid request passed”

The test sends `quantity=0` with an expired test token, the server returns `401`, and the suite passes because the code is in 400–499.

**Solution:** Quantity tests require a valid, authorized token; assert exact `422 VALIDATION_FAILED` and field path. Test expired tokens separately with a valid payload expecting `401`.

### Scenario D — “Data written despite 422 response”

The API creates the record and emits an event before checking quantity, returning `422` after commit.

**Solution:** Add assertions verifying zero orders/outbox events and inspect transaction boundaries. Fix validation-before-commit ordering or architecture compensation; HTTP status tests alone miss this.

### Scenario E — “20-item test fails with duplicate SKU”

To test `maxItems=20`, the generator creates 20 identical `SKU-ABC123` items; the server rejects `DUPLICATE_SKU`.

**Solution:** maxItems tests must use 20 **distinct** SKUs present in the catalog fixture. Test duplicate SKUs as a separate case; do not confuse a domain error with a maxItems check.

### Scenario F — “Unicode maxLength measured in UTF-16”

A JavaScript client uses `note.length`; some emojis count as 2 code units and get rejected earlier than JSON Schema maxLength.

**Solution:** Specify that the contract counts Unicode code points, verify via appropriate methods such as `Array.from(note).length`, and test emojis/combining marks. Body byte limits are enforced separately.

### Scenario G — “One key, two payloads still create two orders”

Client retries while changing quantity from 1 to 2 under the old idempotency key; the API still creates a second order.

**Solution:** Keys must bind to request fingerprints and scope. Per the example, return `409 IDEMPOTENCY_KEY_CONFLICT` with no new side effects. Test both same-payload retries and different-payload retries.

### Scenario H — “Two instances handle the same key”

Two `POST` requests with the same key hit two instances concurrently; earlier sequential tests always passed.

**Solution:** Use concurrency tests with a barrier in a test environment, verifying shared atomic claims/transactions/idempotency stores and final order count equals 1. The server may return in-progress or replay per contract.

### Scenario I — “Schema valid yet able to read other tenant”

`GET /orders/{id}` returns `200` and a valid `OrderResponse` for both tenant A and tenant B tokens.

**Solution:** That is an object-level authorization bug. Add cross-tenant GET tests checking status/response leak nothing and checking backend/gateway authz; schema validation cannot replace security tests.

### Scenario J — “Adding a field breaks deepEqual”

Server adds a new optional field under an open contract; deep-equal against the old JSON fixture fails.

**Solution:** Validate schema per unknown-fields policy and assert fields consumers depend on. If v1 has a closed schema, a new field may be breaking; never blindly delete tests—verify against the old contract.

### Scenario K — “Large body passes because bytes weren’t measured”

Tests only count `note` at 200 characters without checking serialized UTF-8 bytes and decoded request limits.

**Solution:** Separate code points from body bytes, testing `maxLength` and the 16 KiB limit independently. If the byte threshold cannot be reached by any schema-valid request, note the constraint and design an appropriate ingress check.

### Scenario L — “New SDK green, old SDK crashes”

Provider changes `total.amount` from `string` to `number`, updating OpenAPI and new tests; legacy consumer SDK still parses as string.

**Solution:** That is a breaking-change candidate. Diff schema versions, run consumer contracts for supported versions, and apply migration/versioning instead of rewriting all tests to fit new code.

### Scenario M — “Gateway returns HTML on unauthorized”

The application always returns Problem Details, yet the gateway returns an HTML page for `401`; service unit tests are all green.

**Solution:** Run provider contract tests through the real ingress/gateway, checking media types/headers/challenges. Standardize gateway errors or deliberately update the contract; testing the service alone misses what clients actually receive.

### Scenario N — “CI timing makes tests flip green and red”

The suite flakes randomly because it asserts every response under 100 ms on a shared runner.

**Solution:** Move performance requirements to dedicated load/performance tests with stable datasets, concurrency, percentiles, and environments; keep functional contract suites asserting deterministic behavior, while testing timeouts/retries via controlled fault injection.

## 22. Evaluating Test Suite Quality with Evidence

A good test suite must prove it **adequately represents the contract**, **catches meaningful bugs**, and **produces trustworthy results**. Do not judge solely by test counts, lines of code, or code coverage.

### 22.1. Build a Requirement → Test → Evidence Traceability Table

| Requirement ID | Commitment | Test IDs | Execution Evidence to Retain |
| --- | --- | --- | --- |
| ORD-CREATE-01 | Valid POST creates order and returns `201/Location` | CT-01, CT-02, CT-72 | Redacted HTTP trace, test order ID, and state |
| ORD-ITEMS-01 | `items` has 1–20 unique SKUs | CT-13–17, CT-50 | Validation results and zero side effects |
| ORD-QTY-01 | `quantity` integer 1–100 | CT-18–26 | Status/code/path, post-request state |
| ORD-SKU-01 | SKU matches pattern and exists in catalog | CT-32–36, CT-51 | Fixtures, properly categorized errors |
| ORD-NOTE-01 | `note` optional/null/string ≤200 code points | CT-04–07, CT-37–38 | Unicode inputs, schema outcomes |
| ORD-AUTH-01 | Only authorized callers create/read orders | CT-61–65 | Principal/scope/tenant (no token leaked) |
| ORD-IDEMP-01 | Retry same key creates no duplicates | CT-11, CT-53, CT-66–68 | Prior outcome, transaction/event counts |
| ORD-ERROR-01 | Errors have exact status, Problem Details, and code | CT-41–60, CT-70–71 | Redacted headers/body and side effects |
| ORD-COMPAT-01 | V1 remains compatible with supported consumers | CT-76–78 | Schema diff, consumer contracts, migration decision |

This is an **illustrative traceability matrix**, not executed test results. Mappings between test IDs and requirements must be **maintained** whenever the contract changes; avoid having “requirements with IDs” where no tests actually run or tests have been skipped.

### 22.2. Assertion Quality

Each test should answer:

1. **Are initial conditions right?** Token, tenant, fixture, catalog, stock, key state.
2. **Does the request vary strictly one intended variable?**
3. **Is the expected result specific?** Exact status, media type, error code, path.
4. **Is the response validated against both schema and semantics?**
5. **Are side effects observed at the right level?**
6. **If the test fails, are logs/traces sufficient to diagnose without leaking secrets?**

A negative test returning `422` without asserting `code` and `errors.path` can miss **rejection for the wrong reason**. A positive test returning `201` without reading back the resource can miss commit failures.

### 22.3. Flakiness Rate and Diagnosability

If a contract suite flips green and red due to unstable test networks, developers lose trust in it. Record:

- Test ID, operation, build version, contract version, fixture/seed, environment.
- Request ID/trace ID for backend correlation, **never logging Authorization tokens or PII payloads**.
- Properly redacted expected/actual results.
- Categorization of setup/fixture, infrastructure, or product-behavior errors.
- Any skipped/quarantined test has an owner, reason, and remediation plan.

Never “fix flakiness” by adding longer fixed `sleep` calls everywhere. Prefer **deterministic setup, fake clocks, bounded deadline polling for eventual consistency, barriers for concurrency, and resource isolation**.

### 22.4. Release Gates and Exceptions

A release policy may include:

| Condition | Action |
| --- | --- |
| Invalid OpenAPI or unresolved `$ref` | Block release |
| Breaking contract change for supported versions | Block or require approved migration/exception |
| Happy path `201` returns wrong body/header | Block |
| Cross-tenant security failure | Block, triage as security vulnerability |
| Negative request creates side effects | Block, investigate transactions/idempotency |
| Contract test flaky due to infra | Investigate and fix infra; never treat green reruns as solid proof |
| Performance regression against agreed SLO | Follow dedicated performance gate with proper profile/load |

Thresholds and exception workflows must be governed by the project; this lesson does not impose one universal release policy on all organizations. However, **never consider a contract verified if core tests were simply skipped**.

## 23. Pre-Publication API Checklist

1. **Contract source:** Do OpenAPI/spec and business behaviors have versioning, owners, and reviews?
2. **Operations:** Are methods, URIs, queries, headers, media types, and statuses explicit?
3. **Happy path:** Does every operation have at least one valid representative success scenario?
4. **Responses:** Are exact status, `Location`/headers, body schema, and business values checked?
5. **Side effects:** After success, is the exact expected resource/transaction created or updated?
6. **Input partitioning:** Does each key field have valid/invalid equivalence classes?
7. **Numeric boundaries:** min−1/min/min+1, max−1/max/max+1 tested for integer or applicable ranges?
8. **Array boundaries:** missing/null/empty, min, max, and max+1 exercised?
9. **String boundaries:** empty, Unicode, patterns, escaping, min/max, and byte limits separated cleanly?
10. **Nullability:** Missing, `null`, `""`, `[]`, and runtime defaults distinguished?
11. **Wrong types:** string/number/boolean/object/array/null not auto-coerced outside contract?
12. **Business rules:** duplicate SKUs, missing SKUs, uniqueness, stock, and states tested?
13. **HTTP negatives:** malformed JSON, wrong `Content-Type`, unsupported `Accept`, wrong method tested?
14. **Error contract:** exact status, media type, `type/code`, and field path checked, avoiding message prose checks?
15. **No side effects on error:** database, outbox, events, and payments asserted per policy?
16. **Authentication:** missing/invalid/expired/audience tokens tested through real gateway?
17. **Authorization:** missing scopes, wrong customer/tenant, field-level, and object-level verified?
18. **Idempotency:** same-key/same-payload retries, different-payload conflicts, concurrency, and retention tested?
19. **Consistency:** GET after POST honors published strong/eventual consistency?
20. **Limits:** body bytes, decompression, item counts, rate/`429`, and quotas enforced properly?
21. **Security hygiene:** test credentials isolated; no token, PII, or stack trace leaks?
22. **Fixtures:** seeded data, tokens, clocks, catalog, and uniqueness namespaces isolated and reproducible?
23. **Schema tests:** requests and responses validated against the right OpenAPI/JSON Schema version?
24. **Consumer tests:** supported SDKs/partners tested before breaking changes?
25. **CI:** lint/spec diff, provider/consumer verification, and security tests run in release pipelines?
26. **Fault detection:** does the suite catch mutations breaking min/max, types, status, or permissions?
27. **Flakiness:** skipped or unstable tests have owners and remediation plans?
28. **Traceability:** key requirements map to test IDs, outcomes, and nonsensitive evidence?
29. **Observability:** failure reports diagnose cleanly without logging secrets/PII?
30. **Release decision:** contract changes have owners, compatibility reviews, and clear rollout/rollback criteria?

## Takeaways

**API contract testing does not stop at “send a valid request and see 200/201.”** Happy paths must verify HTTP status, headers, and response schemas all the way through **business outcomes and side effects**; boundary values need **equivalence classes and boundary value analysis**; invalid requests must be rejected with **stable error codes, safe information, and zero unintended side effects**.

Start from a **contract with explicit rules**, design a valid baseline fixture, and mutate one variable at a time to test min/max, missing/null, types, Unicode, media types, tenant permissions, and idempotency. Use OpenAPI/schema tests to guard data shape; use provider/consumer contracts and gateway testing to prove the **real system** honors commitments. Finally, tie requirements to test IDs and release gates so that as the API evolves, supported integrations **do not silently break, lose data, or create duplicate transactions**.
