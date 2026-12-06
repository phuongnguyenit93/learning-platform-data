# Testing Methods, Status Codes, Headers, and Content Negotiation

An API can return valid JSON data on the success case and still violate the integration contract: `POST` creating a resource returns `200` instead of `201` as documented; an endpoint not supporting `DELETE` returns `404` instead of the appropriate method error; `401` omits `WWW-Authenticate`; a client sends `Content-Type: text/plain` yet the server silently parses it as JSON; or the server returns XML when the client accepts only JSON. These discrepancies send SDKs down wrong branches, corrupt caches, trigger unsafe client retries, and break partner integrations only after deployment.

**HTTP contract testing** must verify **methods, status codes, headers, and negotiated content as a unified whole**. Asserting “response is 2xx” or “body matches schema” is insufficient. You must check whether the request was allowed, whether the status accurately reflects what happened, whether headers give the client enough information to proceed, whether media types match the selected representation, and whether error paths stay consistent.

This lesson belongs to the chapter **Contract Testing and Design Quality Evaluation** of the **INTEGRATION_API_FUNDAMENTALS** module. Aligned with the goal of building API design foundations as communication contracts between systems, it combines request–response modeling, HTTP, errors, security, reliability, performance, and compatibility to build repeatable test suites across server, gateway, SDK, and API version changes.

After this lesson, learners can build a method/status/header matrix, distinguish `Accept` from `Content-Type`, test server-driven content negotiation, verify `204` and `304` carry no body, classify `405/406/415` errors, check authorization/cache/retry headers, and organize automated tests detecting *contract drift*.

## 1. Contract Testing Is More Than Data Testing

Suppose documentation for `POST /v1/orders` states that upon successful creation, the server returns `201 Created`, a `Location` header pointing to the created order, and a body matching the `Order` schema. A test checking only that `response.body.id` exists will **fail to detect** the server switching to `200 OK` or dropping `Location`.

| Aspect | Client's Question | Signals to Test |
|---|---|---|
| **Method** | May I call GET/POST/PATCH/DELETE here? | Actual method; `405` and `Allow` when appropriate |
| **Status** | Did the server read, create, accept, delete, or reject? | `200/201/202/204/304/4xx/5xx` per branch |
| **Headers** | How do I locate resources, authenticate, cache, or retry? | `Location`, `WWW-Authenticate`, `ETag`, `Retry-After`, `Vary`... |
| **Media type** | Is this a representation format I understand? | Request `Content-Type`; response `Content-Type` |
| **Negotiation** | Did the server consider my declared preferences/capabilities? | `Accept`, `Accept-Language`, `Accept-Encoding`, and response metadata |
| **Semantics** | Were there duplicate side effects, bad updates, or unauthorized access? | DB/business postconditions, authorization, idempotency |
| **Compatibility** | Can older SDKs/clients still communicate? | Real tests with old versions, not just new specs |

A change can pass schema validation yet still break clients: a `202` response with a valid body does not mean work is complete like a prior `201`; dropping `Retry-After` can make partner libraries retry too soon.

### 1.1. Complementary Testing Levels

| Test Level | Catches Well | Does Not Guarantee Alone |
|---|---|---|
| **Static OpenAPI lint** | Operations missing response/header specs, duplicate schemas, unclear definitions | Whether the server actually returns those outputs |
| **Schema validation** | Wrong types, missing required, out-of-bounds, media type/schema mismatch | Side effects, status/headers, safe retries |
| **Provider integration test** | Real endpoints with test DB/dependencies | All gateway/CDN behavior and disparate SDKs |
| **Consumer contract test** | Interactions clients depend on | Unrecorded branches or business safety if fixtures lack them |
| **End-to-end through gateway** | TLS, auth, proxies, CORS, compression, routing, caching | Proving all races/chaos scenarios |
| **Semantic/failure test** | Idempotency, final state, network/timeout errors | SDK source compatibility unless clients are built/tested |

Combine multiple levels, each with a clear purpose. Never treat an API smoke test as proof of the entire contract.

## 2. Building a Sample Contract for an Orders API

This lesson uses hypothetical endpoints in the example domain `api.example.test`:

| Endpoint | Expected Methods | Purpose |
|---|---|---|
| `/v1/orders` | `GET` | List readable orders |
| `/v1/orders` | `POST` | Create a new order |
| `/v1/orders/{orderId}` | `GET` | Read a single order |
| `/v1/orders/{orderId}` | `HEAD` | Retrieve metadata when supported |
| `/v1/orders/{orderId}` | `PATCH` | Partially update per rules |
| `/v1/orders/{orderId}` | `DELETE` | Cancel/delete per specific contract |
| `/v1/orders/{orderId}` | `OPTIONS` | Query protocol capabilities/metadata when supported |

Assumptions for this lesson:

- Successful order representation responses use `application/json`.
- Structured business errors use `application/problem+json`.
- JSON create/update requests use `application/json`, while PATCH may publish its own patch media type if implemented.
- Bearer tokens and tenant permissions are enforced server-side.
- On synchronous creation success, the contract picks `201` with `Location`.
- For long-running jobs, another endpoint may pick `202` with a status URL.

This is an **illustrative contract for building tests**. HTTP does not force every POST API to return 201, every DELETE to return 204, or every API to provide PATCH. Tests must follow **published behavior and HTTP Semantics**, rather than forcing status codes to match rigid REST dogma.

### 2.1. A Successful Request and Response

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: "order-demo-810"

{
  "clientOrderRef": "client-810",
  "currency": "VND",
  "items": [{"sku": "SKU-01", "quantity": 2}]
}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord_810",
  "status": "reserved",
  "currency": "VND",
  "items": [{"sku": "SKU-01", "quantity": 2}]
}
```

A solid test checks more than `201` and the body:

1. `Location` header is a valid URI matching the created order.
2. Authorized client can `GET` that resource and receive the matching ID.
3. Creation occurs only once per intent/idempotency key.
4. `Content-Type` accurately reflects the returned representation.
5. Cache and permission headers never inadvertently share private order data.
6. Invalid data, bad permissions, key conflicts, or out-of-stock requests return distinct contract-compliant errors.

## 3. Building a Method Matrix per Resource

HTTP methods carry **semantics**, not just route names.

| Method | Safe per HTTP | Idempotent per HTTP | Testing Focus |
|---|---|---|---|
| `GET` | Yes | Yes | Causes no requested business mutations, returns accurate representation/metadata |
| `HEAD` | Yes | Yes | Matches GET metadata per rules, **no response body** |
| `OPTIONS` | Yes | Yes | Communication capabilities, CORS/preflight if applicable |
| `POST` | No | Not by default | Create/execute contract, 201/202/200, idempotency if supported |
| `PUT` | No | Yes | Repeating identical representation produces no extra intended effect |
| `PATCH` | No | Not by default | Patch media type, concurrency preconditions, patch semantics |
| `DELETE` | No | Yes | Final effect, state after repeated deletes |
| `TRACE` | Yes per HTTP semantics | Yes | Usually disabled on public APIs for security; never enabled by default |

**Safe/idempotent describes request semantics**, not a guarantee that an implementation obeys them. If `GET /v1/payments/charge` actually charges money, the API violates safe expectations; tests must catch that side effect rather than stopping at status 200.

### 3.1. Distinguishing Known Methods from Permitted Methods on a Target

When a server receives a **recognized method** not permitted on the target resource, it typically returns:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "Method not allowed on this resource",
  "status": 405
}
```

On a `405` response, **the server must send an `Allow` header** listing the methods currently permitted for the target resource per HTTP Semantics.

Distinguish:

- `405 Method Not Allowed`: method recognized by the server yet disallowed on the target.
- `501 Not Implemented`: server lacks the functionality needed to support the method; not the normal way to say “POST is disabled on this route.”
- `404 Not Found`: target not found or server chooses not to disclose existence; some APIs intentionally hide unauthorized resources.
- `401/403`: authentication or authorization; may be evaluated before advertising allowed methods to avoid disclosing resources.

Because permissions and resource state influence method disclosure, test 405/Allow using **appropriately authorized fixtures** and clear scope. Do not assume every wrong-method request regardless of caller must return 405 instead of 401/403/404.

### 3.2. `Allow` and CORS `Access-Control-Allow-Methods` Are Different

`Allow` describes methods permitted on the target resource, specifically required in `405`.

`Access-Control-Allow-Methods` is a **CORS** header used with browsers for cross-origin requests, typically on preflight responses. It does not substitute for `Allow` in 405 and does not prove API authorization.

Two separate tests:

```http
OPTIONS /v1/orders/ord_810 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH, DELETE, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Vary: Origin
```

This is **an illustrative CORS contract**; not every preflight returns 204. Browser CORS also depends on credentials mode, requested headers, origin, and cache policy. Tests must verify **disallowed origins are rejected per policy**; never mistake CORS headers for token/permission checks.

## 4. Testing GET and HEAD

For a successful `GET /v1/orders/ord_810`:

```http
GET /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-810-v7"
Cache-Control: private, no-cache

{"id":"ord_810","status":"reserved"}
```

Required assertions:

- `GET` returns a resource the caller has permission to read.
- Status 200 and response media type match specification.
- Body matches schema and business state.
- `ETag`, if present, reflects the authorized selected representation.
- Causes no business side effects like creating orders or charging payments.
- When missing or unauthorized, returns errors/visibility per contract.

For `HEAD` on the same target, the server should supply metadata matching GET per HTTP semantics, **sending no response content**.

```http
HEAD /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-810-v7"
Cache-Control: private, no-cache
```

**Do not assert that every HEAD header must match GET byte-for-byte**: HTTP permits omitting certain headers whose values are only determined during content generation. Check contracted metadata and HEAD obligations.

### 4.1. Conditional GET/HEAD Tests

```http
GET /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "order-810-v7"
Accept: application/json
```

If the current validator still matches and the request would succeed unconditionally, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "order-810-v7"
Cache-Control: private, no-cache
```

`304` **carries no body**; client/cache reuses the corresponding stored representation. If the token was revoked, the server must still enforce permissions and never use 304 to confirm unauthorized data.

Additional cases:

| Situation | Outcome to Verify |
|---|---|
| No validator sent | `200`, GET has body |
| Matching `If-None-Match` sent | `304`, no body |
| Stale ETag sent | `200`, new body/ETag |
| Matching weak ETag sent | Weak comparison applies to `If-None-Match` |
| `If-Modified-Since` sent | `304/200` per modification time and contract |
| Both sent | `If-None-Match` takes precedence; `If-Modified-Since` ignored |
| Conditional HEAD sent | No body whether `200` or `304` |
| Unauthorized caller | Never return 304 merely because caller knows ETag |

## 5. Testing POST: Synchronous Creation, Async Acceptance, and Duplicate Handling

Not every POST shares the same success code.

| Operation Meaning | Reasonable Statuses | What Must Be Tested |
|---|---|---|
| Create a new resource | `201 Created` | Resource ID/URI, body, and committed side effects per contract |
| Accepted long-running job | `202 Accepted` | Not yet complete; status lookup path exists |
| Execute action and return immediate result | `200 OK` | Accurate business outcome |
| Execute action successfully with no content | `204 No Content` | Zero response body |
| Request fails conditions | `400/409/422` per contract | Causes no unwanted side effects |
| Rate limit/overload | `429/503` when applicable | Backoff/retry semantics and side-effect safety |

### 5.1. Testing 201 and Location

`201 Created` indicates the request succeeded and created one or more resources. The `Location` header **is commonly used** to identify the primary newly created resource; by standard semantics, not every 201 strictly requires Location. If **the API contract promises Location**, tests must assert it.

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json

{"id":"ord_810","status":"reserved"}
```

Test:

1. Location is valid per contract and does not point to an external domain.
2. ID in response is consistent with the resource at Location.
3. No two orders exist for one valid creation request and safe retries of the same intent.
4. Response matches schema/status published in OpenAPI.
5. If the client cannot GET the resource after creating it, that must be an explicitly documented design choice, not an accidental permission bug.

### 5.2. Testing 202 Differs from 201

Report export job example:

```http
POST /v1/report-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"reportType":"sales","month":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_810
Content-Type: application/json

{"jobId":"job_810","status":"queued"}
```

Tests must confirm **`202` means only accepted for processing**, not that the report file or business result is ready. Clients poll status rather than re-POSTing to “finish faster.”

### 5.3. Testing Idempotency When Supported

For an order creation endpoint with `Idempotency-Key`, include at least:

- Two POSTs with same key and **same payload**: create no duplicate resources or side effects.
- Initial request finishes yet response is lost: retry with same key retrieves outcome/reference per contract.
- Same key with different payload: mismatch rejected, never silently creating another order.
- Two requests with same key arriving **concurrently**: atomic claim, no race creating duplicates.
- Different keys representing genuinely distinct intents: apply independent business constraints rather than merging them silently.
- Expired key TTL with unknown state: lookup/reconcile rather than minting a new intent.

Never evaluate idempotency by HTTP status alone; inspect **actual order, charge, or notification counts**.

## 6. PUT, PATCH, and DELETE Must Be Tested by Semantics

### PUT

Per HTTP, PUT has idempotent semantics for the requested effect. Tests send **the exact same request multiple times** and compare target state after each; response status codes need not be identical across calls.

For instance, initial resource creation via PUT may return `201`, while subsequent overwrites return `200` or `204` per contract. **The intended effect** must equal one execution, even if technical logs/metrics increment.

### PATCH

PATCH is not idempotent by default. Distinguish:

```json
{"status":"disabled"}
```

from:

```json
{"incrementBy":1}
```

If the business contract defines “set status to disabled,” the operation may be idempotent. If “increment counter,” retries may increment twice. Tests must verify patch format and semantics; for example, `application/merge-patch+json` differs from `application/json-patch+json`.

If an endpoint supports PATCH, it may advertise accepted patch media types via `Accept-Patch`, typically on OPTIONS or appropriate responses. RFC 5789 defines this header; do not confuse it with request `Accept` for response media types.

```http
OPTIONS /v1/orders/ord_810 HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, DELETE, OPTIONS
Accept-Patch: application/merge-patch+json
```

This response is **illustrative**; `Accept-Patch` is not mandatory on every API. If docs state the server accepts `application/merge-patch+json` yet the backend accepts only `application/json`, that is contract drift.

### DELETE

A contract may return `204 No Content` for a successful DELETE:

```http
DELETE /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 204 No Content
```

Test repeat calls per contract: they may return `404` or another status, yet **the target effect remains that the resource is no longer served per published semantics**. If DELETE actually initiates an async cancellation or refund job, distinguish acceptance state from final business state.

**Never assume DELETE means “physical DB delete.”** It may deactivate, transition a state machine to cancelled, or start another lifecycle—all effects must be documented and tested.

## 7. Reading Status Codes by Group and by Concrete Contract

| Group | General Meaning | Testing Focus |
|---|---|---|
| `1xx` | Intermediate information | Handled at protocol level by client/gateway, not treated as final outcome |
| `2xx` | Request succeeded per specific status | `200/201/202/204/206` have distinct meanings |
| `3xx` | Redirection or cache/conditional handling | `301/302/307/308`, conditional `304` |
| `4xx` | Client-side error per HTTP semantics | Validation, permissions, method, negotiation, preconditions, quota |
| `5xx` | Server unable to fulfill request as requested | Never assume side effects did not occur |

Never assert generically “every `2xx` means final business success” or “every `5xx` is safe to retry.” Before each test, identify **which signal proves the actual effect completed**.

### 7.1. Statuses Warranting Dedicated Tests

| HTTP | Primary Interpretation | Example/Assertion |
|---|---|---|
| `200 OK` | Request succeeded and returns representation per method | GET has schema-valid body |
| `201 Created` | Resource created | POST creates, Location if contracted |
| `202 Accepted` | Accepted for processing, may be incomplete | Job ID/status URL, do not treat as done |
| `204 No Content` | Succeeded, no response content | Body is genuinely empty |
| `206 Partial Content` | Returns slice per valid range request when supported | `Content-Range`, exact byte ranges |
| `304 Not Modified` | Conditional GET/HEAD may use cached representation | No body, matching validators/metadata |
| `400 Bad Request` | Request has syntax/validation issue per contract | Error body, zero side effects |
| `401 Unauthorized` | Missing/invalid credentials | `WWW-Authenticate` challenge present |
| `403 Forbidden` | Caller lacks permission | No out-of-scope content/operation leaked |
| `404 Not Found` | Target missing or intentionally hidden | Visibility matches policy |
| `405 Method Not Allowed` | Method disallowed on target | **`Allow` present** |
| `406 Not Acceptable` | No representation matches preference; server refuses | Verify Accept/contract |
| `409 Conflict` | Conflicts with current state | Business error code and resolution guidance |
| `412 Precondition Failed` | `If-Match`/HTTP condition unmet | Data not updated |
| `415 Unsupported Media Type` | Request representation format/coding unsupported | Never falls back to parsing as another format |
| `422 Unprocessable Content` | Syntactically valid content violating semantics | Clear business rule error code |
| `429 Too Many Requests` | Rate limit exceeded | Quota, backoff, `Retry-After` if present |
| `500/502/503/504` | Internal/gateway/overload/timeout error | Never assume transaction rolled back |

`206` and range conditions need testing only on endpoints contracted for partial downloads. Do not force every JSON endpoint to return 206.

### 7.2. Status Is Part of Versioning and Compatibility

If a server previously returned `201` on creation and switches to `202` when queuing jobs, even if the new body still includes `orderId`, that can be a **semantic breaking change**. Legacy SDKs may mark orders complete prematurely. Keep status checks in contract regression suites rather than ad-hoc snapshots.

## 8. Testing Body Absence on 204 and 304

These two statuses are easily mishandled by frameworks or middleware.

```http
HTTP/1.1 204 No Content
```

```http
HTTP/1.1 304 Not Modified
ETag: "order-810-v7"
```

**Never send empty JSON like `{}` or `[]`.** Statuses 204/304 carry no response content. Metadata headers may still appear per HTTP rules.

Test code should not assume `Content-Length: 0` is always mandatory: HTTP has specific rules for Content-Length on 204/304, and frameworks manage this header automatically. Tests should verify **zero body bytes**, rather than enforcing an invalid header rule.

```javascript
const response = await fetch(resourceUrl, {
  method: "DELETE",
  headers: { Authorization: "Bearer <test-token>" }
});

if (response.status !== 204) {
  throw new Error("Contract requires 204 for successful DELETE");
}

const body = await response.arrayBuffer();
if (body.byteLength !== 0) {
  throw new Error("204 must have no response body");
}

// Never call response.json() on 204.
```

For `304`, also test that the prior condition genuinely matched the validator, the representation was stored, and caches never serve the wrong variant/tenant.

## 9. Headers Are Contract Conditions, Not Decoration

A missing header can prevent a client from completing a workflow even when the JSON body is valid.

| Header | Role | When to Test |
|---|---|---|
| `Content-Type` | Media type of message representation | Responses with body, requests with body |
| `Accept` | Client preference for response media type | Multiple representations/406 |
| `Location` | Target URI, typically created resource/job | Create POST or redirects when contracted |
| `WWW-Authenticate` | Authentication challenge | **Required on 401** |
| `Authorization` | Request credentials | All protected operations |
| `Allow` | Permitted methods | **Required on 405** |
| `Accept-Patch` | Supported patch document media types | PATCH capability if published |
| `ETag` | Representation validator | GET/HEAD/304, conditional reads |
| `Last-Modified` | Time-based validator | Conditional GET when contracted |
| `Cache-Control` | Caching policy | Public/private/no-store/no-cache |
| `Vary` | Request headers affecting response selection | Language, encoding, origin, media type |
| `Retry-After` | Suggested retry timestamp or delay | 429/503/3xx when applicable |
| `Content-Encoding` | Actual content coding of representation | gzip/br compression |
| `Content-Language` | Intended language of representation | When API negotiates language |
| `Content-Range` | Byte range returned | 206/416 when Range supported |
| `Access-Control-Allow-Origin` | Browser CORS policy | Cross-origin and preflight |
| `Idempotency-Key` | Identifies repeated intent (request, per contract) | Side-effecting POST and retries |
| `ETag/If-Match` | Guards concurrent updates | Preconditioned PUT/PATCH/DELETE |

**Not every header in this table is required on every response.** Distinguish standard HTTP obligations from optional API-published commitments. Assert a header only when required by the test condition or standard HTTP semantics for that scenario.

### 9.1. 401 and WWW-Authenticate

Example for a Bearer-protected resource:

```http
GET /v1/orders/ord_810 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/auth-required",
  "title": "Authentication required",
  "status": 401
}
```

Per HTTP, a server generating 401 must send **at least one** matching challenge in `WWW-Authenticate`. Tests check:

- Header exists with valid basic syntax.
- No private content returned.
- Missing/invalid credential errors differ from valid-credential missing-permission errors.
- Header never echoes raw tokens, passwords, or secrets into responses.
- Scheme/realm/scope attributes match the real API authentication protocol.

`403 Forbidden` typically means the server understood the request yet refuses authorization; a challenge is not required. Some APIs return 404 to avoid disclosing unauthorized resources. Tests must follow that policy and ensure differing responses do not create an enumeration channel.

### 9.2. 429, 503, and Retry-After

`Retry-After` takes two forms: delay-seconds or an HTTP-date.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429
}
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 10:30:00 GMT
```

This header is **not mandatory on every 429/503**. If the API promises to return it under certain conditions, tests must verify parsing and values: non-negative delay-seconds or valid HTTP-date, plus bounded retry/timeout behavior.

**`Retry-After` does not prove a prior POST had no side effects.** Reliability tests must combine method, idempotency, and business state rather than wait duration alone.

## 10. Content-Type and Accept Solve Two Different Questions

This is one of the most common confusions when writing API tests.

| Header | Direction | Meaning |
|---|---|---|
| `Content-Type` | Attached to content **being sent** in request or response | “What media type represents this message's body?” |
| `Accept` | Client sends in request | “Which response media types do I prefer/accept?” |
| `Accept-Language` | Client sends in request | “Which languages do I prefer?” |
| `Content-Language` | Server returns when applicable | “Which language is this representation intended for?” |
| `Accept-Encoding` | Client sends in request | “Which content codings do I accept?” |
| `Content-Encoding` | Server describes actual content coding | “How has this body been encoded/compressed?” |

Example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"clientOrderRef":"client-810","items":[{"sku":"SKU-01","quantity":2}]}
```

- `Content-Type: application/json` declares **the request body is JSON**.
- `Accept: application/json` declares **the client wants a JSON response**.
- Neither header replaces the other. Sending `Accept` does not turn a request body into JSON.

### 10.1. Cases Typically Leading to 415 Unsupported Media Type

Server accepts only JSON requests, yet client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Accept: application/json

{"clientOrderRef":"client-810"}
```

Under an `application/json`-only contract, an appropriate response is:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported request format",
  "status": 415
}
```

Tests must confirm the server does not silently parse `text/plain` bodies as JSON merely because they “look like JSON.” Also test missing `Content-Type` when a body is present and `application/xml` when unsupported.

### 10.2. 400 Differs from 415 and 422

These three errors can occur on the same endpoint for distinct reasons:

| Request | Problem | Typical Contract Status |
|---|---|---|
| `Content-Type: text/plain`, JSON-looking body | Unsupported media type | `415` |
| `Content-Type: application/json`, body `{bad json` | Malformed JSON syntax | `400` |
| `Content-Type: application/json`, body has `quantity: 0` with schema min 1 | Valid JSON syntax, fails validation/semantics | `400` or `422` per contract |
| `Content-Type: application/json`, schema-valid body yet out of stock | Business state conflict | `409` or contract-defined error |

An API is not forced to classify all schema validation errors as 422. What must be tested is **consistent adherence to published classification** so clients can distinguish fixing requests from waiting/retrying.

`415` can also relate to **unsupported request content coding**, not just MIME/media types. When testing compressed uploads, check `Content-Encoding` too.

## 11. Content Negotiation: Accept and Representation Selection

A client may accept multiple media types with preference weights:

```http
GET /v1/orders/ord_810 HTTP/1.1
Accept: application/json;q=0.9, application/xml;q=0.4, */*;q=0.1
```

`q` is a quality factor between 0 and 1 per HTTP syntax; `q=0` means **not acceptable**, and omitting q defaults to 1.

If the server supports both JSON and XML, it can choose JSON matching capabilities and preferences. Avoid naive tests asserting “pick the first listed item” while ignoring `q`, media-range specificity, and negotiation rules.

### 11.1. Accept Test Matrix

| Request Accept | Server Supports | Behavior to Test |
|---|---|---|
| `application/json` | JSON | Returns JSON, matching Content-Type |
| `application/xml` | JSON only | Per contract: `406` or fallback if server decides to ignore Accept per HTTP |
| `application/json, application/xml;q=0.5` | JSON and XML | Picks right format per algorithm/contract |
| `application/json;q=0, application/xml;q=1` | XML available | Never chooses JSON as client-accepted |
| `*/*` | JSON | JSON may be selected |
| No Accept header | JSON | Per HTTP, client accepts any media type; server uses published default |
| `application/*` | JSON | JSON may be selected |
| Malformed Accept header | — | Handled per HTTP parser and policy; never picks a risky format arbitrarily |

**`406 Not Acceptable` is not the only valid choice in every scenario.** HTTP allows an origin, when no representation matches preferences, to **return 406** or disregard preferences and return another representation chosen by the server. Thus a test asserting “Accept XML on JSON-only API → must always be 406” is valid only if **the API published a strict negotiation policy**.

For predictable client integration, **choose and document explicitly**: whether the API enforces strict 406 or falls back, what the fallback is, and that response `Content-Type` always accurately describes the actual format.

### 11.2. Strict Negotiation Contract Example

Suppose the API returns only JSON and commits to rejecting XML-only requests:

```http
GET /v1/orders/ord_810 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/not-acceptable",
  "title": "No acceptable representation available",
  "status": 406
}
```

Formatting the error as `application/problem+json` here is **the API's convention for error responses**, not proof the server satisfied Accept XML. Document the API's error/negotiation policy, especially for clients having only an XML decoder.

Another system might ignore preferences and return JSON; test per that policy if that is the committed behavior. Either way, avoid **returning a mismatched Content-Type** or sending a body differing from its declared media type.

## 12. Accept-Language, Content-Language, and Vary

If the API returns localized messages/descriptions:

```http
GET /v1/catalog/products/sku_1 HTTP/1.1
Accept-Language: vi, en;q=0.5
Accept: application/json
```

The server may choose Vietnamese:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language

{"id":"sku_1","name":"Jacket"}
```

Test scenarios:

- Supported language: receives data/metadata in the right language.
- Unsupported language: fallback or `406` per published policy.
- Missing Accept-Language: default locale matches contract.
- Multiple languages with q-values: sensible choice per application algorithm.
- Cache/CDN: `Vary: Accept-Language` when selection depends on that header.

**`Vary` does not grant access or automatically isolate tenants.** If responses differ by identity, use private/no-store or partition caches by trusted identity rather than expecting `Vary` to solve authorization.

### 12.1. Watch Translated Error Messages

A Problem Details response with localized `title/detail` should still carry stable `type/code`. Clients must never branch on translated prose.

Example:

```json
{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "code": "INSUFFICIENT_STOCK"
}
```

If `title` changes to another language while `code` stays intact, SDKs continue working. Contract tests should assert **machine-readable fields** and verify localization separately, avoiding verbatim matching of all human-readable messages unless contracted.

## 13. Accept-Encoding, Content-Encoding, and Compression

Clients supporting gzip can send:

```http
GET /v1/catalog/products HTTP/1.1
Accept: application/json
Accept-Encoding: gzip
```

Server chooses the compressed representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "catalog-v12-gzip"
```

The body must actually be gzip-compressed. `Content-Type: application/json` still describes the media type of the content **after decoding content coding**.

Tests:

1. Decompressed body yields schema-valid JSON.
2. `Content-Encoding` matches actual transmitted bytes.
3. Vary/cache keys distinguish encoding choices when needed.
4. Uncompressed responses use distinct strong ETags when representation bytes differ.
5. If client sends `Accept-Encoding: gzip;q=0, identity;q=1`, server must not pick gzip as an accepted coding.
6. Never compress secrets alongside attacker-controlled input in side-channel-prone contexts; evaluate compression in security reviews.

Some HTTP client libraries **auto-decompress** and may alter how headers/content appear to application code. Test “raw wire bytes” at the right layer; do not assert gzip magic bytes on a body already auto-decompressed by the library.

## 14. Representation Variants and Caching: Compatibility Testing

When the same URI has multiple representations, validators/cache metadata must bind to the **selected representation**.

| Variant | What Differs | What to Test |
|---|---|---|
| JSON vs. XML | Media type | `Accept`, `Content-Type`, `Vary` where appropriate |
| VI vs. EN | Language | `Accept-Language`, `Content-Language`, `Vary` |
| Gzip vs. identity | Content coding | `Content-Encoding`, `Accept-Encoding`, strong ETag |
| User A vs. User B | Data/permissions | Auth, private cache, zero leakage |
| Schema version via media type | Field set/semantics | Right version, SDK compatibility |
| Query filter/sort/page | Selected result | Cache key includes URI/query, ETag matches result |

### 14.1. 304 Must Relate to the Exact Variant

Suppose a client holds the Vietnamese version with ETag `"product-vi-v5"` and switches to English. The server must not return `304` causing the client to reuse Vietnamese JSON for an English request if the contract specifies separate representations.

Similarly, if authorization or field projection changed, an old ETag does not prove the caller may still view those fields.

Test through **CDN/gateway**, not just origin: caches can collapse keys wrongly or alter Content-Encoding after origin generated a strong ETag.

## 15. What Should OpenAPI Describe for Automated Testing?

An OpenAPI 3.1 spec should clearly declare methods, request content types, responses, and contracted headers.

Abbreviated example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created synchronously
          headers:
            Location:
              description: URI of newly created order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          description: Authentication required
          headers:
            WWW-Authenticate:
              schema:
                type: string
        '409':
          $ref: '#/components/responses/Problem'
        '415':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      required: [clientOrderRef, items]
      properties:
        clientOrderRef:
          type: string
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
  responses:
    Problem:
      description: Error per Problem Details
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type:
                type: string
              title:
                type: string
              status:
                type: integer
              code:
                type: string
```

In this example, `Location` is documented as a header because **this API promises** Location on 201. The snippet does not yet list `GET/HEAD/OPTIONS/DELETE` or all statuses; production docs must expand to match real behavior.

### 15.1. What Must Not Be Inferred Automatically from Specs

OpenAPI can define 405 or 406 responses, yet omitting them **does not mean the server may violate HTTP semantics**; conversely, not every endpoint must explicitly list every error response in OpenAPI if documentation conventions differ. Tests must combine:

- Protocol obligations from HTTP RFCs.
- API-specific published cases.
- Real business data/flows.
- Security and access permissions.
- How existing clients consume headers/statuses.

A schema validator can only verify a response **once you know which case it belongs to**. It does not prove GET is safe, DELETE is idempotent, or 202 backed a real job.

## 16. Building Test Matrices Through Intentional Combinations

Do not take the unbounded Cartesian product of every method, status, Accept, Content-Type, auth, locale, and encoding. Pick cases **targeting risks and guaranteeing contract coverage**.

A matrix typically has axes:

```text
METHOD × RESOURCE × AUTH × REQUEST_MEDIA × ACCEPT × SERVER_STATE
       × CONDITIONAL_HEADERS × CACHE_VARIANT × CLIENT_VERSION
```

Order creation endpoint example:

| Case | Method | Request Media | Accept | Auth | State | Expectation |
|---|---|---|---|---|---|---|
| A1 | POST | JSON | JSON | Authorized | Valid | 201, Location, Order JSON |
| A2 | POST | text/plain | JSON | Authorized | — | 415 per contract |
| A3 | POST | Malformed JSON | JSON | Authorized | — | 400 per contract |
| A4 | POST | JSON | XML only | Authorized | Valid | 406 if strict negotiation |
| A5 | POST | JSON | JSON | Missing | — | 401, WWW-Authenticate |
| A6 | POST | JSON | JSON | Unauthorized | — | 403/404 per policy |
| A7 | POST | JSON | JSON | Authorized | Out of stock | 409, business code |
| A8 | POST same key | JSON | JSON | Authorized | Already created | No second order created |
| A9 | PUT on collection | JSON | JSON | Authorized | Method disallowed | 405, Allow |
| A10 | GET one order | No body | JSON | Authorized | Exists | 200, content-type/schema |
| A11 | GET + If-None-Match | No body | JSON | Authorized | Unchanged | 304, no body |
| A12 | HEAD one order | No body | JSON | Authorized | Exists | 200 metadata, no body |

**Test data must be deterministic**: order fixtures, stock, users/tenants, error injection, cache states, and clocks controlled by the test. Avoid environments with fluctuating live inventory/users that cause flaky tests.

## 17. Test Automation: From Requirement to Assertion

TypeScript/JavaScript examples using `fetch` and the Node test runner illustrate response checks. These are **templates to adapt to your system**, not claims that a demo endpoint is live.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const baseUrl = process.env.TEST_API_BASE_URL;
const token = process.env.TEST_API_TOKEN;

test("POST create order obeys 201, Location, and Content-Type", async () => {
  const key = "order-contract-test-" + crypto.randomUUID();
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": key
    },
    body: JSON.stringify({
      clientOrderRef: key,
      items: [{ sku: "SKU-TEST", quantity: 1 }]
    })
  });

  assert.equal(response.status, 201);

  const location = response.headers.get("location");
  assert.ok(location, "201 per contract must include Location");
  assert.match(response.headers.get("content-type") ?? "",
               /^application\/json(?:;|$)/i);

  const order = await response.json();
  assert.equal(typeof order.id, "string");
  assert.ok(location.endsWith("/" + order.id));

  // Add GET via Location, schema validation, and DB side-effect checks.
});

test("POST with wrong media type returns 415", async () => {
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "text/plain",
      Accept: "application/json"
    },
    body: '{"clientOrderRef":"bad-media"}'
  });

  assert.equal(response.status, 415);
});

test("GET with matching ETag returns 304 without body", async () => {
  const url = baseUrl + "/v1/orders/ord_fixture_1";
  const first = await fetch(url, {
    headers: { Authorization: "Bearer " + token, Accept: "application/json" }
  });
  assert.equal(first.status, 200);

  const etag = first.headers.get("etag");
  assert.ok(etag, "fixture/contract requires ETag");
  const second = await fetch(url, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json",
      "If-None-Match": etag
    }
  });

  assert.equal(second.status, 304);
  assert.equal((await second.arrayBuffer()).byteLength, 0);
});
```

Notes when bringing examples into real projects:

- In Node ESM, if global `crypto` is unavailable in the runtime, import `randomUUID` from `node:crypto`. Sample tests assume `crypto.randomUUID` exists.
- Order creation depends on valid SKU inventory fixtures and keys; dedicated test environments and cleanup are needed.
- `fetch` implementations may auto-follow redirects or auto-decompress; configure to test at the right layer.
- When response media types include a charset parameter, compare `Content-Type` using a media-type parser rather than fragile exact string equality.
- For 204/304, use `arrayBuffer` to verify empty bodies; never call `response.json()`.
- Contract tests should integrate OpenAPI schema validation and business postcondition checks, not manual assertions alone.
- Never leak real tokens or real order IDs into CI logs.

### 17.1. Testing Disallowed Methods

```javascript
test("PUT to collection returns 405 and Allow", async () => {
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "PUT",
    headers: { Authorization: "Bearer " + token }
  });

  assert.equal(response.status, 405);
  const allow = response.headers.get("allow");
  assert.ok(allow, "405 must include Allow");

  const methods = allow.split(",").map(x => x.trim().toUpperCase());
  assert.ok(methods.includes("GET"));
  assert.ok(methods.includes("POST"));
  assert.ok(!methods.includes("PUT"));
});
```

Run this case only when the contract truly **forbids PUT on the collection** and the fixture has appropriate permissions. Never test 405 on a nonexistent target or an unauthenticated request blocked at the auth gateway and blame the server for returning 401/404.

### 17.2. Testing Content Negotiation Under a Strict Contract

```javascript
test("JSON-only API rejects Accept XML-only", async () => {
  const response = await fetch(baseUrl + "/v1/orders/ord_fixture_1", {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/xml"
    }
  });

  // Valid only because the sample API publishes strict negotiation.
  assert.equal(response.status, 406);
});
```

Do not apply this assertion to every API regardless of policy; HTTP permits servers to ignore preferences when no matching representation exists, so the specific integration contract must define expected behavior.

## 18. Negative Testing and Error Evaluation Order

A request can simultaneously use the wrong method, lack permission, and carry an unsupported body. Which error does the server return first?

```text
POST /v1/orders/ord_810
Authorization: invalid
Content-Type: text/plain
Accept: application/xml
```

There is no single global order every API must use in every circumstance. Explicit security policy and contracts are needed:

1. **No resource leakage**: for unauthenticated callers, return 401 instead of confirming method/resource existence.
2. **Do not process untrusted data** before essential baseline checks pass.
3. **Zero side effects** when requests are rejected.
4. **Consistent responses** so SDKs do not guess based on accidental middleware ordering.
5. **Actionable guidance**: media-type errors differ from permission errors, without leaking out-of-scope details.

### 18.1. Pairwise Testing and Mandatory Cases

When matrices grow large, use pairwise/covering arrays to reduce combinations while supplementing with **critical-path tests** for:

- Authentication/authorization combined with conditional caching.
- POST timeouts/retries and idempotency.
- Wrong Content-Type + unsupported Accept.
- Bodyless HEAD/204/304 through the gateway.
- 405 Allow on real targets.
- 429/503 and Retry-After/backoff.
- Malformed JSON, oversized bodies, missing media types.
- Business effects when DELETE/PUT/PATCH repeat.
- Secrets/PII checks in responses and logs.

Pairwise reduces test count, yet **does not prove full semantics or eliminate all higher-order bugs**.

## 19. Security: HTTP Contracts Must Be Verified on Every Branch

A functionally working API with wrong headers can still leak information.

| Risk | Required Test |
|---|---|
| Overly permissive CORS | Untrusted origins receive no CORS privileges against policy |
| Private responses in shared caches | `Cache-Control`, cache partitioning, and auth work together |
| 304 served despite expired token | Auth checked before conditional evaluation |
| Location redirects to foreign domain | `Location` never contains untrusted hostnames or secrets |
| 401 missing challenge | Valid `WWW-Authenticate` present |
| Error body contains token/internal stack | Problem Details leaks no credentials/PII |
| HEAD reveals unauthorized resource | HEAD enforces same scope as GET |
| OPTIONS/CORS mistaken for authorization | Real requests still enforce tokens/roles |
| Content sniffing | Exact response `Content-Type`; browser-facing APIs consider `X-Content-Type-Options: nosniff` |
| Compression with secret content | Evaluate compression side channels by context |

**Tests must traverse the same gateway/middleware as production** because auth, CORS, caching, and compression often live outside application code.

Not every endpoint needs `X-Content-Type-Options`; it is a prudent safeguard for browser-facing contexts rather than a fixed HTTP Semantics requirement for all APIs.

## 20. Testing Across Proxies, CDNs, and SDKs

Each layer can alter requests or responses:

```mermaid
flowchart LR
  C["Client / SDK"] --> P["CDN / Reverse proxy"]
  P --> G["API gateway"]
  G --> A["Origin API"]
  A --> D["Database / dependencies"]
```

| Layer | Common Contract Bugs |
|---|---|
| SDK | Adds wrong Accept, parses 204 as JSON, follows unsafe redirects |
| Browser | CORS preflight, credential mode, caching, auto-decompression |
| CDN | Cache key ignores Vary, serves wrong language/tenant |
| Gateway | Turns 4xx into 200, strips Allow/WWW-Authenticate/Retry-After |
| Proxy compression | Changes Content-Encoding or ETag inconsistently with body/headers |
| Origin | Wrong status, media type, schema, side effects/transactions |
| Dependency | Times out after committing, 5xx does not prove rollback |

Maintain **two test tracks**:

- **Origin/provider contract tests:** verify core logic, fast, stable fixtures.
- **End-to-end transport contract tests:** through production-like gateway/CDN to catch header rewrites, redirects, compression, CORS, auth, and caching.

Never trust controller unit tests alone if the production gateway alters statuses or strips essential headers.

## 21. Version Compatibility and Contract Drift

A contract **drifts** when server behavior diverges from documentation or what SDKs/consumers depend on.

Changes requiring evaluation:

| Change | How It Can Break Clients |
|---|---|
| GET previously returned JSON, now defaults to XML | Legacy decoders fail |
| Order creation POST switches 201 to 202 | Client assumes work finished |
| Changing 409 to 422 | Breaks error mapping/retry logic |
| Removing Location | Client loses resource URL |
| Dropping WWW-Authenticate on 401 | Client cannot complete challenge/flow |
| Dropping ETag or altering cache policy | Increases load or serves stale data |
| Adding new response enum/status | Strict SDK decoder fails |
| Changing Problem Details Content-Type | Client error parser breaks |
| Changing CORS allowed headers | Browser preflights fail |
| Changing PATCH media type | SDK sends unsupported patch format |
| Changing q-value/locale handling | Client receives unexpected language/format |

Test against **older SDKs still within the support window** and issue deprecation/migration notices before contract-impacting changes. Never equate “HTTP is still 2xx” with compatibility.

## 22. Building a Contract-Testing CI Pipeline

A practical workflow:

```mermaid
flowchart TD
  A["OpenAPI/contract change"] --> B["Lint & diff per policy"]
  B --> C["Build server / test fixtures"]
  C --> D["Provider test: method/status/header/media type"]
  D --> E["Schema + semantic/state tests"]
  E --> F["Consumer contract & SDK compatibility"]
  F --> G["Gateway/CORS/cache/compression checks"]
  G --> H{"Passes quality gate?"}
  H -->|No| X["Block release + report drift"]
  H -->|Yes| I["Canary/rollout"]
  I --> J["Production monitoring & contract probes"]
```

Key steps:

1. **Versioned contract sources:** OpenAPI, business rules, error-code/header specs.
2. **Isolated test fixtures:** identity, orders, stock, clock, locale, cache state.
3. **Static checks:** method/response declarations, codegen, breaking diffs.
4. **Runtime tests:** status/headers/body/content negotiation and side effects.
5. **Consumer tests:** active SDKs with real parsers/serializers.
6. **Gateway tests:** CORS, cache, 304, redirects, compression.
7. **Failure injections:** 429/503, timeouts, upstream failures, stale preconditions.
8. **Change reviews:** once contracts are published, breaking changes require migration/deprecation.
9. **Post-deploy observability:** errors by operation/client/tenant, status distributions, Accept/Content-Type mismatches.

**Never snapshot entire raw responses**: timestamps, requestIds, dates, and ETags legitimately change. Assert exact invariants and normalize uncontracted fields, without ignoring critical fields just to turn tests green.

## 23. Comprehensive Test Matrix

The table below serves as a topic-based test checklist. “Right” always means **aligned with HTTP and the contract of the API under test**.

| ID | Scenario | Primary Assertion |
|---|---|---|
| `CT-001` | Valid GET resource | 200, Content-Type, schema |
| `CT-002` | Valid HEAD resource | Matching metadata, no body |
| `CT-003` | Unauthorized GET | 401/403/404 per policy, no data leaked |
| `CT-004` | Missing GET resource | 404 per visibility |
| `CT-005` | GET matching If-None-Match | 304, no body |
| `CT-006` | GET stale ETag | 200 with new representation |
| `CT-007` | GET with both If-None-Match and If-Modified-Since | If-None-Match takes precedence |
| `CT-008` | Synchronous create POST | 201; Location if contracted |
| `CT-009` | Async job POST | 202, status URL/job ID |
| `CT-010` | POST same idempotency key | No duplicate side effects |
| `CT-011` | POST same key, different payload | Mismatch per error contract |
| `CT-012` | Repeated identical PUT | Idempotent intended effect |
| `CT-013` | PATCH with published media type | Correct operation and mutation |
| `CT-014` | PATCH unsupported media type | 415 per contract |
| `CT-015` | PATCH with stale If-Match | 412, no overwrite |
| `CT-016` | Successful DELETE | 204 without body if chosen by contract |
| `CT-017` | Second DELETE | Postcondition still holds |
| `CT-018` | Disallowed method | 405 and **`Allow`** |
| `CT-019` | Server-unsupported method | Distinguish 501 from 405 appropriately |
| `CT-020` | OPTIONS metadata | Allow/Accept-Patch if published |
| `CT-021` | OPTIONS preflight valid origin | CORS headers/credentials policy |
| `CT-022` | OPTIONS preflight invalid origin | No CORS access granted outside policy |
| `CT-023` | Content-Type text/plain on JSON-only POST | 415 |
| `CT-024` | Malformed JSON with application/json | 400 per contract |
| `CT-025` | Valid JSON violating business rule | 409/422 with error code |
| `CT-026` | Accept application/json | Response media type JSON |
| `CT-027` | Accept XML-only on JSON-only API | 406 if strict contract |
| `CT-028` | q-weighted Accept | Picks media type per contract |
| `CT-029` | Missing Accept header | Published default format |
| `CT-030` | Accept-Language VI/EN | Content-Language and localized data |
| `CT-031` | Vary by language | CDN does not mix variants |
| `CT-032` | Accept-Encoding gzip | gzip bytes/Content-Encoding/decoding |
| `CT-033` | Accept-Encoding identity | Does not return gzip against preference |
| `CT-034` | Gzip vs. identity ETag | Strong validator matches each representation |
| `CT-035` | 204 response | No body |
| `CT-036` | 304 response | No body, accurate cache metadata |
| `CT-037` | 401 response | **`WWW-Authenticate` present** |
| `CT-038` | 403/404 other tenant | No resource leaked |
| `CT-039` | 429 with Retry-After if promised | Parseable value, proper retry |
| `CT-040` | 503 with Retry-After if promised | Backoff and deadline |
| `CT-041` | 502/504 after upstream commit | No duplicate side effects |
| `CT-042` | 206 Range download | Accurate Content-Range and bytes |
| `CT-043` | Schema/version change | Old SDKs unbroken per policy |
| `CT-044` | Gateway header rewrites | No dropped/corrupted required headers |
| `CT-045` | Auth-scoped caching | Never serves wrong user/tenant |
| `CT-046` | Problem Details | Accurate type/code/status, no secret leaks |
| `CT-047` | Oversized body | Enforces size limit/HTTP contract without overload |
| `CT-048` | Retry storm/429 | Load limits and Retry-After honored |

This table is a **suggested checklist for selecting tests**; not every endpoint needs all 48 behaviors. An endpoint without PATCH, Range, or XML only needs “unsupported” tests where relevant; never invent expectations outside the contract.

## 24. Practical Scenario: API Returns Valid Data Yet Violates the Contract

A team updates a proxy to compress bodies and centralize error handling. After deployment, three problems appear:

1. Calling `PUT /v1/orders` (unsupported), the gateway returns `405` **without `Allow`**.
2. Calling GET with `Accept: application/xml` on a JSON-only API committed to strict negotiation, the gateway returns `200` with JSON body, yet changes `Content-Type` to `text/plain`.
3. Sending a matching `If-None-Match`, origin returns `304` properly, yet middleware appends `{}` as a body.

**Questions:**

- What does Case 1 violate despite the right status code?
- Does Case 2 violate one or multiple parts of the contract?
- In Case 3, why did status-only tests miss the defect?
- Should tests sit at origin or gateway?
- If legacy clients use JSON-only SDKs, what are the post-deploy risks?

**Solutions:**

- **Case 1:** HTTP `405` requires `Allow`. Tests must assert that header, not just status.
- **Case 2:** Under a strict contract, the server should return 406 when XML-only is unsupported; if returning JSON, it must never attach the wrong Content-Type. Both negotiation and response metadata violate the contract.
- **Case 3:** 304 has no response content. Middleware adding `{}` breaks HTTP semantics and can corrupt caches/clients.
- **Test placement:** Test both origin and the path through the gateway to pinpoint which layer broke; deployment quality gates must cover the real route.
- **SDK risk:** Parsers may reject `text/plain`, caches may mishandle 304; status/header-driven error handlers may fail to execute.

This exercise shows why **method + status + headers + representation** must be tested as one cohesive contract.

## 25. Anti-Patterns to Avoid

**“Just assert status is in 2xx.”** `201`, `202`, and `204` denote different outcomes.

**“405 status alone is enough.”** Omitting `Allow` still violates HTTP obligations.

**“OPTIONS returning Access-Control-Allow-Methods tests all methods.”** CORS never replaces router authorization or `Allow`.

**“Content-Type and Accept are the same.”** One describes the message body; the other states client response preferences.

**“Accept application/xml returning JSON must always error.”** 406 is not mandatory under HTTP in all cases; tests must match the published API negotiation policy.

**“application/json;q=0 still accepts JSON.”** `q=0` explicitly marks that media range unacceptable.

**“204/304 can send {} for easier parsing.”** Those statuses carry zero response content.

**“Unauthorized GET still returns 304 if ETag matches.”** Conditional requests never replace authorization.

**“Every successful POST must return 201.”** Only when creating resources; 200/202/204 fit other use cases.

**“Retry-After makes retrying POST safe.”** Side effects may have occurred; idempotency and reconciliation are needed.

**“Schema tests alone suffice.”** Headers, statuses, caching, method semantics, and side effects lie outside pure schema validation.

**“Proxies stripping headers is minor.”** Gateways can break challenges, CORS, caches, Location, and client retries.

**“Local OPTIONS/CORS tests prove production works.”** CORS/gateways vary by environment; end-to-end testing is required.

**“Require byte-identical snapshot matches for whole responses.”** Dynamic Date/ETag/requestId values validly change; assert meaningful invariants.

**“If a new SDK passes, all old clients work.”** Supported legacy versions must be tested for status/media-type/header handling.

## 26. Pre-Release Quality Checklist

- [ ] Every operation lists permitted methods and behavior for unsupported methods.
- [ ] `405` + `Allow` tested against properly authorized targets.
- [ ] GET/HEAD/PUT/DELETE tested for safe/idempotent semantics where applicable.
- [ ] POST tested for creation/acceptance/no-content (`201/202/204`) per contract.
- [ ] HEAD/204/304 contain zero response body.
- [ ] Statuses 200/201/202/204/304/4xx/5xx have dedicated assertion branches rather than generic “pass/fail.”
- [ ] 401 includes `WWW-Authenticate`; 403/404 leak no unauthorized data.
- [ ] 201 includes `Location` and consistent ID when promised by API.
- [ ] Wrong request `Content-Type` handled as 415; malformed JSON as 400 or matching contract.
- [ ] `Accept`, q-values, wildcards, absent Accept, and 406/fallback tested per published policy.
- [ ] Response `Content-Type` always matches actual body; never label JSON as text/plain.
- [ ] `Accept-Language`, `Content-Language`, and `Vary` match served variants.
- [ ] `Accept-Encoding`/`Content-Encoding`, compression, and strong ETags verified end-to-end.
- [ ] CORS preflight grants permissions strictly to allowed origins/methods/headers per policy.
- [ ] ETag/Last-Modified/If-None-Match/If-Match and 304/412 work with auth enforced.
- [ ] 429/503 honor Retry-After/backoff policies if contracted; prevent retry storms.
- [ ] Error bodies carry machine-readable codes and never log/return secrets.
- [ ] Idempotency, post-commit timeouts, and actual write side-effect counts verified.
- [ ] Fixtures exist for malformed JSON, unsupported media, missing auth, wrong tenant, and business conflicts.
- [ ] OpenAPI responses/headers/media types align with runtime and SDKs.
- [ ] Provider tests, consumer tests, and end-to-end gateway/CDN tests run.
- [ ] Supported legacy SDK versions tested alongside deprecation/migration policies.
- [ ] CI quality gates block unintended contract changes; canaries monitor status distributions and 4xx/5xx.
- [ ] Optional design choices (e.g., strict 406, Location, Accept-Patch) are explicitly tied to **specific contracts** rather than presented as universal HTTP mandates.

**Conclusion:** An API with strong contract quality does more than return schema-valid JSON. It uses the right **methods**, picks **status codes** reflecting real outcomes, supplies **required headers**, and negotiates **representations** consistent with client capabilities. Testing these elements alongside permissions, idempotency, business state, and gateways catches drift before SDKs and partner systems pay the price in production.

### Reference Standards

- **RFC 9110 — HTTP Semantics**: methods, safe/idempotent, status codes, Allow, WWW-Authenticate, Accept, Content-Type, Content-Encoding, conditional requests, and Vary. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9111 — HTTP Caching**: fresh/stale, revalidation, and cache metadata. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 5789 — PATCH Method for HTTP**: PATCH semantics and Accept-Patch. https://www.rfc-editor.org/rfc/rfc5789
- **RFC 6585 — Additional HTTP Status Codes**: 429 Too Many Requests. https://www.rfc-editor.org/rfc/rfc6585
- **RFC 9457 — Problem Details for HTTP APIs**: machine-readable error structure. https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**: operations, requestBody, responses, headers, and content media types. https://spec.openapis.org/oas/v3.1.1.html
- **MDN — HTTP content negotiation**: Accept, language, encoding, and corresponding responses. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Content_negotiation
- **MDN — HTTP status codes**: reference for status code semantics. https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status
- **Pact — Consumer-driven contract testing**: verifying client/provider expectations. https://docs.pact.io/
