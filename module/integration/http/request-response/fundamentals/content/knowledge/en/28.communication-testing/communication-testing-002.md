# Verifying Status Codes Together with Response Data Semantics

A client calls `POST /v1/orders` and receives:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"OUT_OF_STOCK"}
```

A test containing only `assert status == 200` reports **PASS**, even though no order was created in business terms. In another case, the provider returns `201 Created` and JSON containing `id`, yet `Location` points to a different order. Or a CDN returns `304 Not Modified` with a new JSON body, violating `304` semantics. **An HTTP status code alone is insufficient to judge a response valid**: you must evaluate **method, target URL, status, response fields, body, processing flow, and business outcome** together as a whole.

This is the subject of **"Verifying Status Codes Together with Response Data Semantics"**, in the **Communication Testing** chapter of the **HTTP request–response fundamentals** module. The lesson focuses on reading and verifying HTTP messages from client to server across URLs, methods, status codes, headers, bodies, protocol versions, and connections; while also examining caching, redirects, content negotiation, transport errors, and consumer/provider compatibility.

The goal is not to memorize status code tables. The goal is to answer: **"Given this request and system state, does the status accurately express the outcome; and if so, is the response data consistent with that meaning?"**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify `1xx`, `2xx`, `3xx`, `4xx`, and `5xx` without naively equating every `2xx` to "business work completed".
2. Bind **request method, target URI, current resource state, status, headers, and representation body** into one cohesive assertion set.
3. Distinguish `200 OK`, `201 Created`, `202 Accepted`, `204 No Content`, `205 Reset Content`, `206 Partial Content`, and `207 Multi-Status` where extensions apply.
4. Test **no-content** responses: `1xx`, `204`, `205`, `304` messages, as well as `HEAD` responses.
5. Verify `3xx Location`, `304` cache revalidation, `ETag`, `If-None-Match`, `Vary`, and proper method-preserving redirect conditions.
6. Distinguish `400`, `401`, `403`, `404`, `405`, `406`, `409`, `410`, `412`, `413`, `415`, `416`, `422`, `428`, and `429` by scenario.
7. Distinguish `500`/`501`/`502`/`503`/`504` and identify whether failures originated at the origin or gateway.
8. Verify **error representations** such as `application/problem+json` per RFC 9457 without confusing `status` in JSON with the real HTTP status.
9. Verify media types, charsets, content codings, `Content-Length`, body completeness, and appropriate checksums.
10. Separate **DNS/TCP/TLS/QUIC/timeout/reset** errors lacking HTTP statuses from responses having a status yet truncated bodies.
11. Practice verification using `curl`, Java 17 `HttpClient`, JUnit 5, Jackson, and Spring MockMvc where appropriate.
12. Design test matrices, fixture data, negative cases, concurrency/retry cases, and CI checklists for response semantics.

## 2. A Status Code Is Not the Entire Outcome

A valid application response requires at least three verification layers.

```mermaid
flowchart TB
    Q["Request: method + URL + headers + body"] --> S["HTTP response status"]
    S --> H["Response fields: Content-Type, Location, ETag..."]
    H --> B["Body: schema, values, business invariants"]
    B --> O["Cross-check system state / side effects"]
    O --> D{"Entire contract satisfied?"}
    D -->|"Yes"| P["PASS"]
    D -->|"No"| F["FAIL / investigate"]
```

Examples:

| Status | What does status alone tell you? | What else must be checked? |
| --- | --- | --- |
| `200` | Request succeeded per HTTP semantics | Does body represent the right resource? Is Content-Type valid? |
| `201` | Resource created per semantics | Does Location/ID point to the right resource? Created once or twice? |
| `202` | Request accepted for processing | Result **not necessarily finished**; is there a tracking resource/state? |
| `204` | Succeeded, no response content | Body must be empty; did intended state effect happen? |
| `206` | Content is a partial response | Do `Content-Range` and bytes match `Range`? |
| `304` | Representation determined unmodified per conditions | No body; do ETag/Vary and stored representation match? |
| `400` | Client request considered invalid | Right error model, no unintended side effects? |
| `409` | Conflict with resource state | Does business state/context reflect a conflict? |
| `422` | Content understood yet semantically unprocessable | Which field is invalid? Stable error path/code? |
| `503` | Service temporarily unavailable | Is client guided to retry safely; was data committed? |

**An HTTP response can have the "right number" status yet wrong body data; conversely, a reasonable-looking body cannot fix a wrong status.**

### 2.1. Why Inspect the Request First?

`200` is normal for `GET /products/42`, whereas `200` for `POST /orders` may violate a published contract requiring `201`. `304` makes sense only when processing a conditional/cache-validation request under matching conditions. `412` differs from `409` when the request carries `If-Match`.

To assert the right status, tests must know:

- Method and target resource.
- Request fields like `Accept`, `Content-Type`, `Authorization`, `If-Match`/`If-None-Match`.
- Whether the request body is valid.
- Resource existence, current version, and access permissions.
- Whether the provider actually committed, queued, updated, deleted, or failed.
- Whether a proxy/cache may have generated the response along the way.

### 2.2. Status Classes Are Only a Guiding Frame

| Class | Broad meaning | What not to infer |
| --- | --- | --- |
| `1xx` Informational | Provisional info during exchange | That this is the final response or carries response content |
| `2xx` Successful | Request handled successfully for its status type | That all business changes have finished (e.g. `202`) |
| `3xx` Redirection | Further action/condition needed regarding representation/resource | That every `3xx` must have a `Location` redirect |
| `4xx` Client Error | Request has an issue or cannot be fulfilled per semantics | That every `4xx` comes from invalid JSON syntax |
| `5xx` Server Error | Server/gateway failed to fulfill request | That every `5xx` comes from an origin controller bug |

Three-digit codes carry standardized and extension semantics. Never write tests checking only `status / 100 == 2` while ignoring the distinct meanings of `201`, `202`, `204`, or `206`.

## 3. Illustrative API Used Throughout This Lesson

Our hypothetical e-commerce system exposes these operations:

| Operation | Condition | Expected status per sample contract |
| --- | --- | --- |
| `GET /v1/products/42` | Product exists, Accept JSON | `200` + product representation |
| `GET /v1/products/999999` | Product does not exist | `404` + error representation |
| `HEAD /v1/products/42` | Product exists | `200` + metadata, no body |
| `POST /v1/orders` | Valid JSON, in stock, valid auth | `201` + Location + order |
| `POST /v1/orders` | Insufficient stock | `409` + conflict detail |
| `POST /v1/orders` | Quantity out of range | `422` + validation detail |
| `POST /v1/orders/async` | Accepted for background processing | `202` + tracking resource |
| `GET /v1/jobs/{id}` | Job processing | `200` + status `PENDING` |
| `DELETE /v1/orders/{id}` | Canceled successfully, no response content | `204` |
| `GET /v1/products/42` + `If-None-Match` | Validator matches current representation | `304`, no body |
| `GET /v1/reports/7` + `Range` | Byte ranges supported | `206` + partial bytes |
| `PUT /v1/products/42` + stale `If-Match` | Precondition not satisfied | `412` |

All of these are **API contracts designed for learning**, not mandates forcing every REST provider to pick identical `409` or `422` codes. Learners must separate **HTTP protocol semantics** (e.g. `204` has no content) from **business contracts** (e.g. out-of-stock represented as `409`).

### 3.1. Fixture Used for Tests

```text
Product:
  id = 42
  name = "Bút bi"
  priceMinor = 15000
  currency = "VND"
  stock = 10
  ETag = "p42-v3"     (hypothetical opaque value)

Product 999999:
  does not exist

User A:
  permitted to create/read A's orders

User B:
  not permitted to read A's orders

Order:
  ID assigned dynamically, not hardcoded to 9001
```

Fixtures must be seeded/reset or isolated so tests run independently, in parallel, and without touching production.

## 4. HTTP `1xx`: Provisional Responses, Not Final Results

`1xx` is informational; a client may receive **one or more informational responses** before the final response. Never record `100` or `103` as the exchange's final result and stop reading.

### 4.1. `100 Continue`

A client may send `Expect: 100-continue` to ask the server about sending request content:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/json

```

The server may respond:

```http
HTTP/1.1 100 Continue

```

The client then sends the body, and the server must still return a **final response**, such as `201`, `400`, or `415` depending on the request.

**Assertions:** `100` has no response content; never mark the operation successful simply upon receiving `100`. Nor is every server obligated to send `100` for every request carrying `Expect`.

### 4.2. `103 Early Hints`

`103` can convey early hints (such as `Link` preload) before the final response:

```http
HTTP/1.1 103 Early Hints
Link: </static/app.css>; rel=preload; as=style

HTTP/1.1 200 OK
Content-Type: text/html

<html><body>...</body></html>
```

The text example combines two messages for illustration; real HTTP/1.1 uses CRLF framing. **`103` is not a final status**, carries no response content, and does not guarantee the final response will be `200`.

### 4.3. `101 Switching Protocols`

`101` denotes a protocol switch in HTTP/1.1 when a valid upgrade mechanism is used. It is not an ordinary JSON success response; after switching, exchange parsing may transition to another protocol. HTTP/2 and HTTP/3 do not use H1 `101 Upgrade` as a normal step to enable H2/H3.

## 5. `200 OK`: Success Requires the Right Representation

A valid GET:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bút bi","priceMinor":15000,"currency":"VND","available":true}
```

### 5.1. A Meaningful Test

1. Actual status is `200`.
2. `Content-Type` is JSON matching the contract, not `text/plain`.
3. Body parses as a valid JSON object.
4. `id` is a positive integer matching the target product.
5. `name` is a string, `priceMinor` is a non-negative integer, `available` is boolean.
6. `Content-Language` matches the representation if the API supports language negotiation.
7. `ETag`/`Cache-Control`/`Vary` match when the API publishes caching behavior.
8. The response body was received **completely**, not headers alone.
9. GET did not intentionally create orders or mutate outside semantics.

### 5.2. Is `200` with `{"success":false}` HTTP-Invalid?

Not necessarily an **HTTP syntax violation**: a provider may return `200` with an application-level result object. However, if the API committed to reporting business failures via `409`/`422`, this is a **contract violation**. Using `200` for every error causes generic HTTP clients, retries, monitoring, caches, and gateways to misclassify outcomes.

In practice, design HTTP statuses to express appropriate outcomes alongside machine-readable error codes; never claim every `success:false` is prohibited by HTTP standards.

### 5.3. An Empty Collection Is Not Automatically an Error

`GET /v1/products?category=unknown` returning:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"total":0}
```

can be completely valid: the collection exists and the query matched zero items. `404` has its own semantics for target resources; do not return `404` merely because a result array is empty when the contract specifies `200`.

## 6. `201 Created`: Resource Was Created

`201` states the request succeeded and one or more new resources were created. In our sample API, the contract additionally requires a `Location` response header pointing to the newly created order:

```http
HTTP/1.1 201 Created
Location: /v1/orders/9001
Content-Type: application/json
Cache-Control: no-store

{"id":9001,"productId":42,"quantity":2,"status":"CREATED"}
```

### 6.1. Which Parts Are HTTP Semantics and Which Are API Conventions?

- **HTTP `201`**: resource creation occurred per semantics.
- **`Location`**: if present, identifies the primary created resource per rules. `Location` is not strictly mandatory on every HTTP `201`; however, **this API declares it required**, so tests must check it.
- **JSON body**: not every `201` must return JSON. In the sample contract, a JSON response is required.
- **Resource URI**: may be a relative reference or absolute URI per contract; clients resolve safely.
- **Business persistence**: tests should re-query the resource or inspect storage events/state in authorized environments, not blindly trust an `id` string.
- **Concurrency**: identical idempotency keys within supported scope do not create two logical orders.

### 6.2. Right Status Yet Wrong Location

```http
HTTP/1.1 201 Created
Location: /v1/orders/7007
Content-Type: application/json

{"id":9001,"productId":42,"quantity":2,"status":"CREATED"}
```

If `7007` is not the created resource, the contract **FAILS** even though status and JSON schema are right. Tests need not hardcode `9001`; extract `id` and cross-check the location path / GET resource.

### 6.3. Can POST Return 200 or 204?

Yes, depending on semantics and contract. Not every POST **creates a resource**: POST can execute an action and validly return `200` or `204` when designed appropriately. Only when the `POST /v1/orders` contract commits to `201` for creation success is that expectation enforced.

## 7. `202 Accepted`: Accepted for Processing, Completion Not Guaranteed

Suppose exporting a report takes several minutes:

```http
POST /v1/reports/exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"range":"last_30_days"}
```

Server returns:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-47
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-47","state":"PENDING"}
```

**`202` does not promise the work succeeded or will eventually succeed.** The job may continue, fail, or be canceled.

### 7.1. Two Result Layers to Test

**HTTP submission layer:**

- `202` per contract.
- Tracking URI/ID present if promised by the API.
- Valid body/state, e.g. `PENDING`/`QUEUED`.
- Does not imply the report file already exists.

**Operation lifecycle layer:**

- `GET /v1/jobs/job-47` returns valid state progression.
- When `SUCCEEDED`, valid result URI/metadata exist.
- When `FAILED`, machine-readable failure code exists.
- No infinite polling; bounded timeouts/backoff and auth/ownership enforced.
- Retrying submission checks idempotency without creating unintended extra export jobs.

### 7.2. Sample Polling Responses

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-47","state":"RUNNING","progress":55}
```

and eventually:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-47","state":"SUCCEEDED","result":"/v1/reports/files/47"}
```

`GET` returns `200` because the job status resource was read successfully; the `state` value expresses the async operation's progress. This is an application contract, not a special HTTP `200` meaning "job finished".

## 8. `203 Non-Authoritative Information` and Response Provenance

`203` indicates a successful response whose metadata/representation was modified by a transforming proxy compared to the origin response per relevant semantics. It **does not mean** `200` failed or the origin sent bad data. In systems behind CDNs/reverse proxies:

- Know which proxy transforms representations.
- `Content-Type`/`Content-Encoding`/`Content-Length`/`ETag`/digest metadata must match the actual representation.
- Caching/integrity rules still apply.
- Never hardcode tests insisting every proxy transformation must return `203`; behavior depends on protocol semantics, proxies, and contracts.

The test focus remains **whether the representation the client receives meets requirements and whether status fits the contract**.

## 9. `204 No Content`: Success with **No Response Content**

Example successful order cancellation:

```http
DELETE /v1/orders/9001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <sample-token>

```

Response:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Test checks:

1. Status `204`.
2. No response content; **not JSON `{}`, `null`, `"ok"`, or an extra newline byte in a body**.
3. Relevant response metadata may appear when allowed by HTTP semantics/contract.
4. Order is canceled/deleted in business terms.
5. Retrying `DELETE` preserves idempotent intended effect; the second call may receive `404` or `204` depending on contract.
6. Do not assume `204` always forces connection closure; H1 persistence can continue if valid.
7. Do not demand `Content-Length: 0`: for `204`, servers **must not send `Content-Length`** per HTTP semantics.

### 9.1. Why Not Return `204` with JSON?

`204` terminates at the end of the header section per framing rules; adding a JSON body can break client/proxy parsing or corrupt the next H1 exchange. If you need to return a representation containing result/error data, choose an appropriate status and clear contract, such as `200` with a body.

### 9.2. Verifying Side Effects

If a server returns `204` while the order stays active when the contract specifies immediate cancellation/deletion, the test must **FAIL**. Some DELETE APIs have async or soft-delete semantics; verify the exact invariant published by the API.

## 10. `205 Reset Content`: No Content, Requesting View Reset

`205` indicates the server fulfilled the request and wants the user agent to reset the document view (per semantics). It resembles `204` in **producing no response content**, yet its intent for user agents differs.

A proper test checks:

- Status `205` in scenarios where the UI interaction contract calls for it.
- No response content; framing indicates zero length in standard-permitted ways.
- Do not demand a JSON payload containing reset instructions.
- Do not confuse `205` with "data deleted" or "server restarted".

**`205` is rare in JSON service APIs**; do not assign it to every successful POST without a corresponding requirement.

## 11. `206 Partial Content`: Returning Exactly a Slice of a Representation

Client wants to download part of a file:

```http
GET /v1/files/report.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-4
Accept: application/octet-stream

```

A server **supporting byte ranges** may return:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-4/12
Content-Length: 5

hello
```

Assuming the full representation is 12 octets long and the first 5 bytes are ASCII `hello`.

### 11.1. Assertions for 206

- The request actually carried a valid `Range` on `GET`.
- Status `206`, not mistaken for full `200` content.
- `Content-Range` states accurate start/end/complete length.
- Actual response content bytes have length 5 and match the corresponding slice.
- `Content-Length`, if present, agrees with the transmitted content bytes.
- Content coding, validators, `If-Range`, and file versions are handled appropriately.
- If a range request cannot be satisfied or is ignored, the server **may ignore Range and return `200` with the full representation** per HTTP rules; tests must follow the specific range-support contract rather than asserting every `Range` always returns `206`.

### 11.2. Multiple Ranges

If a client requests multiple byte ranges, a provider may return `multipart/byteranges` per rules, each part having its own `Content-Range`. Tests must parse multipart boundaries and check each range/bytes. Do not assume every `206` has a **single** top-level `Content-Range`.

### 11.3. `416 Range Not Satisfiable`

When a range cannot be satisfied against the current representation:

```http
GET /v1/files/report.bin HTTP/1.1
Host: api.example.test
Range: bytes=999-1000

```

May receive:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */12

```

Verify status `416` and `Content-Range` when responding to supported byte-range semantics reporting complete length; do not expect 2 bytes of data. For invalid range syntax or other conditions, responses may vary per rules/contract.

## 12. `207 Multi-Status`: HTTP Success Does Not Mean Every Item Succeeded

`207` is primarily defined by **WebDAV** for results across multiple resources/operations. A `207` response may contain **multiple statuses inside its representation**; you cannot assume "every item is OK" simply because it is 2xx.

```text
Conceptual illustration (not standard WebDAV format):
  overall HTTP status: 207
  results:
    /files/a → 200
    /files/b → 404
```

A WebDAV contract test must parse **the format defined by the WebDAV specification**, rather than assuming `207` is a standard JSON list. In custom batch APIs, if using a similar status, explicitly publish body schemas, per-item results, and what committed.

### 12.1. Batch Success Does Not Imply Atomicity

`200`/`207`/`202` on a batch endpoint **does not guarantee** all items succeeded or transactional atomicity. The contract must state the failure model, partial success, rollback, and response codes clearly.

## 13. Responses **Without Content** and HEAD

A common buggy test rule is "every 2xx status must have a JSON body". The table below is more accurate:

| Case | Response content? | Notes |
| --- | --- | --- |
| `100 Continue`, `103 Early Hints` | **No** | Informational, not final result |
| `101 Switching Protocols` | Not normal HTTP response content | Protocol switch semantics |
| `204 No Content` | **No** | No body sent; no Content-Length |
| `205 Reset Content` | **No** | Zero-length framing per rules |
| `304 Not Modified` | **No** | Validator/cache metadata may be present |
| Response to `HEAD` | **No** | Status/headers may describe GET representation |
| `200` for GET | May have content per operation | Not required to always be JSON |
| `201` for POST | May have content | Sample API requires JSON |
| `202` for POST | May have content | Async status, does not promise completion |
| `206` | Has partial content | Depends on Range/multipart |

### 13.1. `Content-Length` Does Not Always Imply a Body

- A response to `HEAD` **may** carry `Content-Length` describing the content length a corresponding GET would return (per rules), yet **transmits no body**.
- `304` may carry `Content-Length` under specific conditions if equal to the length of the corresponding `200` response; `304` **still has no content**.
- `204` **must not** carry `Content-Length`.
- `1xx` normally has no content; separate `Content-Length` rules apply.
- Do not hardcode assertions demanding `Content-Length == 0` for every no-content response.

### 13.2. BodyHandlers.ofString and Empty Content

`HttpResponse<String>.body()` may return an empty string for no-content responses depending on the body handler; stream-based handlers behave differently. Good tests verify **HTTP semantics** and how the library exposes content, without assuming every runtime returns JSON `null` for `204`.

## 14. `3xx`: Redirect or Cache Validation?

`3xx` covers multiple semantics. Common ones in HTTP communication:

| Status | Primary meaning | Response fields/body to inspect |
| --- | --- | --- |
| `300 Multiple Choices` | Multiple representation choices exist | Server/agent selection mechanism, do not assume Location |
| `301 Moved Permanently` | Permanent redirect | `Location` if present; note historical POST→GET behavior |
| `302 Found` | Temporary redirect | `Location` if present; historical POST→GET |
| `303 See Other` | Points to another resource, typically follow with GET | `Location` if present; fits POST-redirect-GET |
| `304 Not Modified` | Conditional GET/HEAD cache revalidation | **No content; not a Location redirect** |
| `307 Temporary Redirect` | Temporary redirect **preserving method/body** when followed | `Location`, request body replayability |
| `308 Permanent Redirect` | Permanent redirect **preserving method/body** when followed | `Location`, auth/scope |

**Never write a test claiming "every `3xx` is a redirect with a JSON body"**.

### 14.1. 303 Redirect After POST

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: POST /v1/orders (JSON)
    S-->>C: 303 See Other, Location /v1/orders/9001
    C->>S: GET /v1/orders/9001
    S-->>C: 200 OK + order representation
```

Tests should separate **the POST response** from **the post-redirect GET response**; if the client auto-follows, the final `200` can hide the initial `303`. Disable auto-follow to assert each hop individually.

### 14.2. 307/308 Redirects Preserve Method

If `POST` receives `307` or `308` and the client follows, it **must not silently switch to GET**. However, replaying streaming request bodies may be infeasible or unsafe; clients need clear policies for redirects, trust boundaries, and credentials.

### 14.3. Location Changing Origin

A `Location: https://files.example.test/...` can trigger a new request with different DNS/TLS/connections and cookie/auth scopes. Tests must verify redirects do not leak `Authorization` or cookies outside policy. `Location` can be a relative URI-reference, not always an absolute URL.

## 15. `304 Not Modified`: No Body, Cache Combines Stored Representation

Client/cache previously stored:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bút bi"}
```

When stale, client/cache revalidates:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v3"
Accept-Language: vi

```

If the matching representation has not changed:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

```

### 15.1. What Needs Asserting?

1. Conditional GET/HEAD carries an appropriate precondition.
2. Status `304` only when the representation is unmodified per conditions.
3. No response content.
4. `ETag`/`Vary`/cache metadata are consistent.
5. Cache/client can **combine** the stored representation per rules; `304` itself **is not a full JSON product response**.
6. When the resource changes, the old validator no longer matches and the server must respond per semantics (typically `200` with the new representation).
7. If responses vary by language/coding, `Vary` and cache keys prevent serving mismatched variants.

### 15.2. `304` Is Not Equivalent to `204`

`204` is an operation success with no content. `304` is a **cache validation outcome** tied to a previously stored representation. Clients must not treat `304` as "resource does not exist" or "successful empty JSON body".

### 15.3. Out-of-Order Conditional Requests Easily Produce False Tests

If a fixture updates the resource between the initial GET and revalidation, `ETag` may change and `304` will no longer apply. Pin/seed test state or use deterministic versions; do not assert 304 in production environments with uncontrolled concurrent writes.

## 16. `400 Bad Request` and `422 Unprocessable Content`: Syntax vs Semantics

An API accepting JSON may distinguish:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":
```

This body is incomplete JSON. The provider may return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/invalid-json","title":"Invalid JSON","status":400}
```

Whereas a request whose JSON parses cleanly yet has an invalid value:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":0}
```

Our sample API chooses:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/validation","title":"Invalid order","status":422,"errors":[{"field":"quantity","code":"OUT_OF_RANGE"}]}
```

### 16.1. Is 422 Mandatory for Validation?

**No.** HTTP allows multiple choices of error status depending on conditions; an API can publish `400` for both JSON syntax and schema validation. Tests must follow the **published contract**, not assume a single framework's conventions.

What matters is:

- Bad input never triggers `500` from an unhandled exception.
- Error status matches the **error category** defined by the API.
- Error body carries machine-readable type/code and field paths when required by contract.
- **No unintended side effects**: the order must not commit after validation fails.
- Never leak stack traces, DB table names, credentials, or PII.

### 16.2. `400` Is Not a Catch-All Name for Every Failed Request

`401`, `403`, `404`, `405`, `406`, `409`, `412`, `415`, and `422` each carry distinct semantics. Mapping everything to `400` prevents consumers from telling whether auth needs refreshing, a resource is absent, a conflict needs state resolution, or the content type must change.

## 17. `401 Unauthorized`, `403 Forbidden`, and `404 Not Found`

### 17.1. Missing Valid Authentication: 401

```http
GET /v1/orders/9001 HTTP/1.1
Host: api.example.test
Accept: application/json

```

If the API protects the route and credentials are missing:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

**When a server emits `401`, HTTP semantics require `WWW-Authenticate` containing at least one applicable challenge.** Tests should not only assert status, but also verify the right authentication challenge scheme and confirm tokens are never leaked in error details.

The name `Unauthorized` can mislead: `401` primarily concerns **missing/invalid authentication credentials**, not an authenticated user who is forbidden.

### 17.2. Authenticated Yet Insufficient Permissions: 403

User B has a valid token yet is not allowed to view user A's order:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/access-denied","title":"Forbidden","status":403}
```

**`403`** indicates the server understood the request yet refuses to authorize it. Verify **no order data is returned**, even when status `403` is right. An API may also use **`404` to avoid disclosing the existence of a forbidden resource** per security policy.

### 17.3. Resource Absent or Concealed: 404

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/not-found","title":"Not Found","status":404}
```

`404` does not prove a product **permanently never exists**. It indicates the server could not find or does not wish to disclose the target resource at the time of the request per semantics.

Tests should separate fixtures:

- Uncreated ID → `404` per contract.
- Existing ID yet user lacks read permission → `403` or concealment `404` per policy.
- Syntactically invalid ID → may be `400` or `404` depending on route contract.
- Resource previously existed and was permanently deleted → may be `410 Gone` if the server knows and wishes to express permanence.

### 17.4. Security Must Be Verified Alongside the Body

A `404` whose JSON contains `"ownerEmail":"a@example.test"` is a **data leak**. A `403` with a stack trace or SQL query is also broken. The right status does not replace privacy/security invariants.

## 18. `405 Method Not Allowed` and `Allow`

An endpoint accepts `GET` and `HEAD` yet disallows `DELETE`:

```http
DELETE /v1/products/42 HTTP/1.1
Host: api.example.test

```

May return:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Type: application/problem+json

{"type":"about:blank","title":"Method Not Allowed","status":405}
```

**`405` requires an `Allow` field** listing methods currently supported by the target resource per HTTP semantics. Tests must verify the value matches the API rather than merely checking "Allow exists even if empty/wrong".

Comparison:

| Status | Primary condition |
| --- | --- |
| `405` | Method is understood by the server yet **not allowed** on the target resource |
| `501 Not Implemented` | Server lacks the functionality to support that method per semantics |
| `403` | Server refuses request due to policy/permissions, not pure method mapping |
| `404` | Target resource is absent or concealed |

A reverse proxy/security filter may intercept requests before the controller; tests verifying method mapping need appropriate auth and test tier setup.

## 19. `406 Not Acceptable` and `415 Unsupported Media Type`

These two statuses are often swapped because both involve content types.

### 19.1. `406`: Consumer Requests an Unsatisfiable Representation

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/xml

```

API has only JSON and **contract chooses rejection**:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/not-acceptable","title":"Not Acceptable","status":406}
```

Not every server is required to return `406` when no representation matches; HTTP permits other responses depending on negotiation. In our sample contract, the behavior is published so tests enforce it.

### 19.2. `415`: Consumer Sends an Unsupported Request Content Format

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

productId=42,quantity=2
```

Provider accepts only JSON → `415 Unsupported Media Type` per contract.

### 19.3. Check Both Request and Response Fields

- `Content-Type` describes the **present request/response content**.
- `Accept` states which **response representation** the consumer wants.
- `Content-Encoding` describes representation coding, which can cause `415` if request content coding is unsupported.
- `Accept-Encoding` lists codings the consumer accepts; it **does not force the server to compress**.
- `Vary: Accept`/`Vary: Accept-Encoding` matter when caches store variants chosen from those fields.

**Never conclude `406`/`415` from a single field alone** if an auth/routing layer generated a different response earlier.

## 20. `409 Conflict`, `412 Precondition Failed`, and `428 Precondition Required`

These statuses arise frequently in stateful resource updates or optimistic concurrency.

### 20.1. `409`: Business/Resource State Conflict

Suppose a user creates an order with `quantity=20` when stock=10:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/stock-conflict","title":"Insufficient stock","status":409,"available":10}
```

This is the **sample API's contract**, not a mandate that every out-of-stock system must return `409`. Tests must verify stock remains consistent and no order is created when business policy dictates rejection.

### 20.2. `412`: HTTP Precondition Evaluates to False

Two clients both read `ETag: "p42-v3"`. Client A updates and ETag changes; client B sends:

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
If-Match: "p42-v3"
Content-Type: application/json

{"name":"Bút bi xanh","priceMinor":15000}
```

The server evaluates `If-Match` against the new resource state and the precondition is false:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/stale-etag","title":"Precondition Failed","status":412}
```

Assertions:

- Status `412`, resource not updated using the stale ETag.
- Do not demand an exact ETag string formula; ETag is an **opaque validator**.
- `If-Match` uses **strong comparison** per HTTP semantics.
- If the current ETag matches, the request may proceed to business validation and return another status.

### 20.3. `428`: Provider Requires Conditional Requests

An API may stipulate that updates **must** carry `If-Match` to prevent lost updates. If omitted:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/precondition-required","title":"Precondition Required","status":428}
```

`428` is an appropriate policy choice when the server requires a precondition, not a mandatory status on every PUT. Tests must distinguish **missing precondition** (`428` per contract) from **present precondition evaluating false** (`412`).

## 21. `408 Request Timeout`, `413 Content Too Large`, `431 Request Header Fields Too Large`

### 21.1. `408` Must Be a Real HTTP Response

`408 Request Timeout` indicates the server did not receive a complete request within the time it was prepared to wait. However, **a server closing an idle TCP connection is not required to send `408`**. If a client gets a socket reset/timeout without an HTTP response, never fabricate a log entry saying "HTTP 408".

### 21.2. `413` Concerns Request Content Limits

When request content exceeds the server/proxy limit, the provider may return `413 Content Too Large`. Verify:

- Right status when size exceeds policy.
- Request is not committed unexpectedly.
- Error response body is not oversized and leaks no server internals.
- `Retry-After` may appear when the limit is temporary per semantics.

### 21.3. `431` Concerns the Request Field Section

`431 Request Header Fields Too Large` differs from `413`: the cause lies in oversized **request headers/fields**. Robustness tests in authorized labs can test oversized headers, though gateways may reject before the origin controller or close connections before emitting a status. Do not assume every header-too-large event guarantees `431` reaches the client.

### 21.4. Proxy Statuses May Differ from Origin Statuses

If ingress caps body at 1 MiB while origin allows 10 MiB, a 2 MiB request may receive `413` from ingress without the origin **ever seeing it**. Tests must state whether they are verifying the **gateway contract** or the **origin contract**.

## 22. `429 Too Many Requests` and Rate-Limit Responses

`429` indicates the client sent too many requests within a window/quota context per policy.

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
Cache-Control: no-store

{"type":"https://api.example.test/problems/rate-limit","title":"Too Many Requests","status":429}
```

### 22.1. What to Check Besides 429?

- Does the limiter actually trigger at the right quota/scope (user, token, IP, route...)?
- Does it avoid leaking another user's rate-limit state?
- Does `Retry-After`, if published, have valid syntax (delay-seconds or HTTP-date), not assuming integers only?
- Was the business operation prevented from committing when rate-limited?
- Does the client apply backoff/upper bounds/retry budgets instead of hammering immediately?
- When the quota resets, are valid requests served again?
- If the gateway generates `429`, the origin may never receive the request.

`Retry-After` is guidance; consumers must apply safe policies rather than assuming a retry right at that timestamp will succeed.

### 22.2. `429` Differs from `503`

`429` focuses on requester/scope rate limiting; `503` focuses on the service being temporarily unavailable/overloaded/in maintenance. Systems apply different policies to these statuses; tests must read **semantics and metadata**, not lump both into "always retry".

### 22.3. Do Not Cause a DoS to Test Rate Limits

Never fire tens of thousands of requests at production to force `429`. Use test environments, controllable quotas/clocks, or test hooks, limit traffic, and clean up.

## 23. `500`, `501`, `502`, `503`, `504` and Where Errors Occur

| Status | Semantics | Testing focus |
| --- | --- | --- |
| `500 Internal Server Error` | Server encountered unexpected condition preventing fulfillment | Error model leaks no internals, alerting |
| `501 Not Implemented` | Server lacks functionality required to fulfill request (typically method) | Do not confuse with `405` |
| `502 Bad Gateway` | Proxy/gateway received invalid response from upstream | Which hop produced `502`, was there a valid upstream HTTP response? |
| `503 Service Unavailable` | Temporarily unable to serve due to overload/maintenance | Retry-After if applicable, do not assume commit/no-commit |
| `504 Gateway Timeout` | Proxy/gateway did not receive timely upstream response | Upstream timeout differs from client TCP connect timeout |
| `505 HTTP Version Not Supported` | Server does not support HTTP major version in request | Protocol support, do not confuse with API path `/v1` |

### 23.1. Illustrative Gateway Failure

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Origin

    C->>G: GET /v1/products/42
    G->>O: Forward GET
    Note over O: Fails to respond before upstream deadline
    G-->>C: HTTP 504 Gateway Timeout + error body
    Note over C: HTTP status generated by gateway, not origin 504
```

If the gateway generates `504`, the origin controller **may never have returned HTTP `504`**. Tests must separate the **response status on the client-facing hop** from the upstream/transport root cause.

### 23.2. `503` Does Not Prove POST Did Not Commit

A server/gateway can encounter a response error after the origin already committed side effects, especially in distributed workflows. If `POST /orders` hits `503` or connection loss, never retry unconditionally. Use a **server-backed idempotency key**, read-after-write reconciliation, or transaction result queries.

### 23.3. 5xx Bodies Must Still Be Safe

A `500` carrying `{"password":"...","sql":"SELECT ..."}` is a security regression. Error models should be stable (type/code/trace reference), redacted, and free of user secrets or internal infrastructure topology.

## 24. `application/problem+json`: Error Data Is a Real Representation

RFC 9457 defines **Problem Details for HTTP APIs**. Example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-quantity",
  "title": "Invalid quantity",
  "status": 422,
  "detail": "quantity must be from 1 to 99",
  "instance": "/v1/orders",
  "errors": [
    {"field": "quantity", "code": "OUT_OF_RANGE"}
  ]
}
```

Key members:

| Member | Role |
| --- | --- |
| `type` | Identifies problem type; `about:blank` carries default semantics |
| `title` | Human-readable summary of the problem type |
| `status` | HTTP status code for this problem occurrence when included in body |
| `detail` | Specific explanation for this occurrence, may vary/localize |
| `instance` | Reference identifying the specific occurrence per rules |
| Extension fields | E.g. `errors[]`, `traceId` if published by contract |

### 24.1. HTTP Status Line / `:status` Remains Authoritative

If the actual HTTP response is `422` yet JSON contains `"status":200`, tests must catch the **inconsistency**. Body `status` **does not replace** the real HTTP status; nor should tests assume every error response contains a `status` member, as RFC 9457 does not require every field to appear.

### 24.2. Title/Detail May Be Localized

With `Accept-Language: vi`, a provider may select Vietnamese descriptions. Consumers should not parse natural-language `detail` strings for business logic. Rely on stable `type`/extension `code` values and test required fields.

### 24.3. 404 Responses Are Not Problem Details by Default

An API may use its own error envelope:

```json
{"error":{"code":"PRODUCT_NOT_FOUND","message":"Product not found"}}
```

If the contract uses this format, test that schema. **Do not force every HTTP `4xx`/`5xx` to return Problem Details**; RFC 9457 is a standardized format, not a universal HTTP status requirement.

### 24.4. An Error Response Does Not Become Success Just Because It Has JSON

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"error":{"code":"INSUFFICIENT_STOCK"}}
```

If the API commits to reporting out-of-stock as `409`, this is a **status/representation mismatch**. Conversely, a `409` with malformed JSON or invalid `Content-Type` also fails the contract.

## 25. Body Schema and Business Invariants: Test Deeper Than JSON Parse

A body:

```json
{"id":42,"name":"Bút bi","priceMinor":"15000","currency":"VND","available":true}
```

parses cleanly as JSON yet **`priceMinor` is a string**, violating the integer contract.

### 25.1. Separating Classes of Right and Wrong

| Class | Example bug |
| --- | --- |
| Syntax | `{"id":42,` is not valid JSON |
| Data type | `"priceMinor":"15000"` instead of integer |
| Presence | Missing required `id` |
| Nullability | `"name":null` when only string is allowed |
| Range | `priceMinor=-1` when min is 0 |
| Domain | `currency:"ZZZ"` when unsupported |
| Referential | `GET /products/42` yet body has `id=43` |
| State consistency | `POST /orders` returns `201` yet DB has no order |
| Security | `GET /orders/A` leaks B's data |
| Temporal | Async job reports `SUCCEEDED` yet result does not exist, violating contract |
| Cache | `ETag` stays unchanged despite representation change needing invalidation |
| Compression | `Content-Encoding:gzip` yet bytes fail to decompress |

### 25.2. JSON Object Property Order

```json
{"id":42,"available":true}
```

and:

```json
{"available":true,"id":42}
```

are normally equivalent in object semantics. Tests should parse and validate fields/types rather than comparing raw JSON strings and failing on key order or whitespace.

### 25.3. Do Not Hardcode Random IDs and Timestamps

When `POST` creates a new order ID, tests should verify ID type/format, matching `Location`, and queryability, rather than always demanding `9001`. `Date`/`createdAt` can be checked for presence/format/expected tolerance using controlled clocks. Hardcoded snapshots flake easily.

### 25.4. Nullable Differs from Missing

`{"discountPercent":null}` differs from `{}`. If the response schema marks a field optional yet number-only when present, `null` may be invalid. Validation must distinguish field presence from null values.

## 26. Content-Type, Content-Language, Content-Encoding, and Byte-Level Integrity

### 26.1. Content-Type Declares the Returned Representation

`Content-Type: application/json; charset=utf-8` and `Content-Type: application/problem+json` mean different things. A success JSON API may require `application/json`, while an error may require `application/problem+json` per contract.

Tests should parse media types and parameters per HTTP grammar rather than exact-string-comparing `"application/json"` when valid parameters are permitted.

### 26.2. Content-Language Accompanies Language Negotiation

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi

```

If the provider offers language variants, test `200` + `Content-Language: vi` and Vietnamese body text, while verifying `Vary: Accept-Language` when representation depends on that field and shared caches must distinguish variants.

### 26.3. Content-Encoding Differs from Transfer-Encoding

| Component | Example | Role |
| --- | --- | --- |
| `Content-Encoding` | `gzip`, `br` | Coding of representation content |
| `Transfer-Encoding` | `chunked` | HTTP/1.1 transfer/message framing |
| HPACK | H2 headers | Header field compression, not body compression |
| QPACK | H3 headers | Header field compression, not body compression |
| `Content-Length` | `1234` | Length of content octets when declared per rules |
| `Content-Digest` | Hash digest per structured field semantics | Integrity metadata if used per RFC/contract |

A JSON string 100 Java UTF-16 code units long does not necessarily occupy 100 UTF-8 bytes. When gzipped, wire content bytes differ further. Never compare `Content-Length` with `String.length()`.

### 26.4. Do Not Demand gzip Just Because Accept-Encoding Permits It

`Accept-Encoding: gzip` expresses capability to receive gzip. The server may choose identity when permitted. Tests must follow negotiation semantics/contracts; if the server actually sends `Content-Encoding: gzip`, the body must decompress cleanly and match metadata/chosen representation.

## 27. When Status Is 200 Yet the Body Is Truncated: An **Incomplete** Response

An HTTP client may receive headers:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 100000

```

and then the TCP connection resets after 40000 bytes. HTTP status `200` arrived, yet **the content was not fully received**.

### 27.1. What Must Be Verified for Downloads/Streams

1. Reached **HTTP message completion**, not just headers.
2. If `Content-Length` has a valid value, received content bytes match per protocol semantics.
3. For HTTP/1.1 chunked, received the terminating chunk and trailers if any.
4. For HTTP/2, received `END_STREAM` per stream framing.
5. For HTTP/3, received QUIC request stream FIN per message framing.
6. If checksums/digests/application signatures exist, validate appropriately.
7. If the client cancels mid-stream or times out, tests must classify it as a transfer failure.
8. Never deliver an incomplete file to the user as a successful download.

### 27.2. `200` Response Headers Do Not Guarantee App-Level Success

A server streaming a 1 GiB CSV may send `200` and lose its DB connection midway. At that point, it cannot simply change the already-sent status to `500`. The application must define how clients detect truncated streams, verify checksums, retry ranges, or check job-level result states.

### 27.3. Content-Length May Be Absent

Streaming chunked/H2/H3 responses may not know length in advance. Tests must not treat missing `Content-Length` as an automatic error. Rely on **framing/message completion** and integrity contracts.

## 28. HTTP Statuses vs Network/Protocol Errors: Never Equate Them

| Scenario | HTTP status present? | What tests should do |
| --- | --- | --- |
| Origin returns `503` with body | Yes | Assert 503/error schema, retry policy |
| Gateway generates `504` | Yes if delivered downstream | Assert 504 and identify which hop generated it |
| DNS lookup fails | No | Report name-resolution failure |
| TCP connect refused/timeout | No | Report connect failure; no HTTP exchange occurred |
| TLS certificate/handshake fails | No | Report TLS failure |
| QUIC handshake/path fails | No | Report QUIC/transport failure |
| HTTP/2 `RST_STREAM` | Does not create HTTP status by itself | Stream error; headers may have arrived earlier |
| HTTP/2 `GOAWAY` | Not an HTTP status itself | Connection drain/lifecycle |
| HTTP/3 `CONNECTION_CLOSE` | Not an HTTP status itself | QUIC transport event |
| HTTP `200` headers then truncated content | Status present, **incomplete transfer** | Fail download, reconcile if side effect |
| Pool acquire timeout before send | Not necessarily | Client queue/resource error |

### 28.1. Status 0 Is an SDK Convention, Not HTTP

A browser API/SDK may use `status=0` for network failures. **HTTP has no status code 0**. Telemetry should separate `HTTP_RESPONSE`, `NETWORK_ERROR`, `TIMEOUT`, `PROTOCOL_ERROR`, and `INCOMPLETE_RESPONSE`.

### 28.2. TLS/ALPN and HTTP Versions Are Per-Hop Properties

```mermaid
flowchart LR
    B["Browser"] -->|"h3 QUIC/UDP"| C["CDN Edge"]
    C -->|"h2 TLS/TCP"| G["API Gateway"]
    G -->|"h1 TLS/TCP"| O["Java Origin"]
```

A browser may see `504` over HTTP/3 due to an H2→H1 upstream timeout at the gateway. Do not blame the Java origin solely from the browser-facing protocol. Business status/representation tests must preserve corresponding semantics; test transport versions/ALPN separately when required by contract.

### 28.3. API /v1 Differs from HTTP/1.1

`/v1/orders` is an API path version. HTTP/1.1, HTTP/2, and HTTP/3 are wire/transport versions. A `/v1` API can be served over h3; tests need not force h1 if the provider supports h2/h3.

## 29. Retries and Ambiguous Outcomes: Status May Not Tell Everything

Request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-K

{"productId":42,"quantity":2}
```

Then the client hits a network reset. Possibilities:

1. Request never reached origin.
2. Origin received it yet rejected before commit.
3. Origin committed the order, response lost.
4. Gateway retried internally without client knowing attempts.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /orders, Idempotency-Key K
    G->>O: Forward POST
    O->>D: COMMIT order
    D-->>O: committed
    Note over C,G: Response path reset before client received status
    O-->>G: 201 Created
    Note over C: Outcome uncertain, do not retry blindly
```

### 29.1. Idempotency-Key Must Have a Server-Backed Contract

- Scope: per user/account/operation? Publish it.
- Payload mismatch with same key → reject/`409`/error per policy.
- Same key/payload within window → do not create a second operation.
- Concurrent duplicate requests → prevent double-commit races.
- TTL/key expiry → post-expiry behavior must be clear.
- Retry response replay policy and Location/body consistency.
- Client has bounded retries/backoff/total deadline.

The `Idempotency-Key` header alone **does not guarantee exactly-once execution** if the provider does not implement it.

### 29.2. `Retry-After` Does Not Mean Every Method Is Safe to Retry

`429`/`503` may carry `Retry-After`, yet clients **must not interpret it as guaranteeing safe retries of side-effecting POSTs**. Before retrying, check method semantics, idempotency, and transaction status. `GET`/`HEAD` are generally safer if endpoints obey HTTP safe semantics.

### 29.3. HTTP `202` Does Not Solve Exactly-Once Automatically

`202 Accepted` only says work was accepted for processing; it does not guarantee durable exactly-once queuing, job completion, or duplicate-free retries. If an async submit endpoint is retried, the contract needs deduplication/tracking.

## 30. Test Fixtures and State Matrices to Prevent False Assertions

Every status code must be tested with explicit **preconditions**:

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Product found | Product #42 seeded | GET JSON | `200` + matching product body |
| Product missing | Nonexistent ID | GET | `404` + error representation |
| Read after update | Product version v4 | GET | `200` + new ETag/body |
| Cache validator match | Unchanged version | If-None-Match current | `304` + no content |
| Cache validator stale | Version changed | If-None-Match old | `200` + new representation |
| Create success | Auth, sufficient stock, new key | POST valid JSON | `201`, Location, record exists |
| Create syntax invalid | Auth, invalid JSON | POST | `400`, no commit |
| Create out of range | Quantity=0 | POST | Sample `422`, no commit |
| Stock conflict | Stock=0 | POST quantity=2 | Sample `409`, no commit |
| Async submit | Job accepted | POST exports | `202`, trackable job ID |
| Async completed | Job completed | GET job | `200`, state SUCCEEDED |
| Delete success | Active order, authorized | DELETE | `204`, no body, state updated |
| Unauthorized | No token | GET protected | `401` + WWW-Authenticate |
| Forbidden | Auth user B, order A | GET/DELETE | `403` or concealment `404` per policy |
| Method unsupported | Existing route | Unsupported method | `405` + Allow |
| Wrong Accept | JSON-only API | GET Accept XML | `406` when contract rejects |
| Wrong Content-Type | POST text/plain | POST | `415` |
| Stale If-Match | Resource v4, precondition v3 | PUT | `412`, no overwrite |
| No required precondition | Conditional update required | PUT no If-Match | Sample `428` |
| Rate limit | Quota exhausted | GET/POST | `429`, valid Retry-After if used |
| Temporary downtime | Service maintenance | GET | `503`, error, Retry-After if used |
| Partial range | File length 12 | Range bytes=0-4 | `206`, Content-Range, 5 bytes |
| Unsatisfiable range | File length 12 | Range bytes=999-1000 | `416`, appropriate Content-Range |
| Redirect 303 | Order creation PRG | POST | `303` → GET final resource |
| Redirect 307 | Temporary preserve method | POST | `307` + Location; method preserved if followed |

### 30.1. Do Not Hardcode Statuses from One Framework Outside the Contract

Spring, Express, ASP.NET, proxies, and gateways may pick different default statuses. Tests guard the **published API**, not force every API to match the status conventions of a familiar framework.

### 30.2. Avoid Checking Status Against Unstable Data

If a fixture starts with stock=10 yet a parallel test creates an order, an expected `201` can legitimately turn into `409` from real state. Set up test transactions/resets/isolated tenants and use deterministic clocks/rate-limit quotas where needed.

## 31. Writing Assertions in Order: "Status → Metadata → Representation → Outcome"

A reusable test pattern:

```text
Given:
  defined fixture/resource state and access permissions

When:
  send method + target URL + request fields + intentionally valid/invalid body

Then:
  1. Was a real HTTP response received?
  2. Does final HTTP status match scenario?
  3. Are response fields valid and constrained properly?
  4. Is response content permitted?
  5. If content exists, are type/schema/values/integrity accurate?
  6. Are side effects / resource state consistent with status?
  7. Do security/cache/retry/redirect semantics hold?
```

### 31.1. Example: Three Distinct Outcomes After POST

| Actual outcome | Expected status per sample contract | Body/side-effect checks |
| --- | --- | --- |
| Order created | `201` | `Location`, ID, persisted order |
| Out of stock | `409` | Error type `STOCK_CONFLICT`, no order created |
| Unparseable JSON | `400` | Error type `INVALID_JSON`, no order created |

If the backend returns `201` for all three scenarios, status mapping is wrong. If the backend properly returns `409` yet still creates the order, the **business invariant failed**.

### 31.2. Do Not Pick Status Based on "Whether Data Exists"

`GET /products?filter=unknown` may return `200` with `{"items":[]}`. Empty results do not default to `404`. Conversely, `GET /products/999999` may return `404` because the target resource does not exist. **Resource semantics differ from empty collection values**.

## 32. Practicing with `curl`: Inspecting Responses Before Automating Assertions

Commands below use an **illustrative** hostname; substitute a test API you have permission to access. Status/header/body formats vary by API contract.

### 32.1. Inspecting Status + Headers + Content

```bash
curl --silent --show-error --include \
  --header 'Accept: application/json' \
  'https://api.example.test/v1/products/42'
```

Read:

- HTTP status on the response/final stream line.
- `Content-Type`/`Content-Encoding`.
- `ETag`/`Cache-Control`/`Vary`.
- Whether the JSON body matches product 42.
- If proxied, fields shown reflect the **client-facing hop**; upstream may differ.

### 32.2. Capturing Status Without Printing Output to Terminal

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version} total=%{time_total}\n' \
  'https://api.example.test/v1/products/42'
```

`%{http_code}` represents the status curl received when an HTTP response arrived; network failures can occur without a response. `%{http_version}` is the negotiated version of the **curl transfer**, not API `/v1` or every backend hop.

### 32.3. Creating a Resource and Reading Location

```bash
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --header 'Idempotency-Key: test-order-unique-001' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'
```

Run only on a **test tenant**. Read `201`, `Location`, and the order body; verify the ID in Location matches the new record. Never rely on literal ID 9001 as a long-term assertion.

### 32.4. Checking 304 and Absence of Body

```bash
curl --silent --show-error --include \
  --header 'If-None-Match: "p42-v3"' \
  'https://api.example.test/v1/products/42'
```

If the fixture's ETag is still `"p42-v3"`, the sample contract expects `304` with no content. If the fixture changed or a cache/CDN intervened, recheck preconditions before declaring the provider broken.

### 32.5. HEAD Is Not GET with Body Suppressed

```bash
curl --silent --show-error --head \
  'https://api.example.test/v1/products/42'
```

`--head` sends `HEAD` and displays headers. Do not expect a JSON body like GET. `Content-Length`, if present, describes the corresponding GET content, not that HEAD transfers content.

### 32.6. Checking Partial Content

```bash
curl --silent --show-error --include \
  --header 'Range: bytes=0-4' \
  'https://api.example.test/v1/files/report.bin'
```

If the provider commits to byte-range GET support for a fixture starting with `hello`, expect `206`, `Content-Range: bytes 0-4/12`, and 5 content bytes. If the provider validly ignores ranges per rules, it may return `200` full representation; write contract-specific assertions.

### 32.7. Do Not Let Auto-Redirect Mask 3xx Responses

```bash
# By default, curl does not follow Location without -L.
curl --silent --show-error --include \
  'https://api.example.test/v1/old-products/42'

# Follow redirects to check final response; also inspect the chain.
curl --silent --show-error --location \
  'https://api.example.test/v1/old-products/42'
```

For unsafe methods, understand `301`/`302`/`303`/`307`/`308` and curl's policy. Never follow cross-origin redirects carrying credentials in sensitive tests without verifying trust policies.

### 32.8. curl Exit Code Is Not the HTTP Status

`curl` by default can exit `0` when the HTTP transfer succeeds even if the server returns `422`. `--fail-with-body`, where supported, treats HTTP statuses 400+ as tool failures while preserving the body, yet you must still inspect the status and error schema.

**Never write CI that checks only exit code 0 and declares the contract passing.**

## 33. Java 17 `HttpClient`: Verifying Status and Content at the Right Layer

JDK 17 includes `java.net.http.HttpClient` for HTTP/1.1 and HTTP/2. The standard JDK 17 API has no `HTTP_3` enum. The example below requires a **real test server** at the provided URI; it neither starts a server nor mutates production data.

### 33.1. GET + Conditional GET

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class ProductStatusContractDemo {
    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ProductStatusContractDemo <baseURI>");
        }

        String base = args[0].replaceAll("/+$", "");
        URI uri = URI.create(base + "/v1/products/42");

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest get = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<byte[]> first = client.send(
            get, HttpResponse.BodyHandlers.ofByteArray());

        require(first.statusCode() == 200,
            "GET expected 200, got " + first.statusCode());

        String contentType = first.headers()
            .firstValue("Content-Type").orElse("");
        require(contentType.toLowerCase(Locale.ROOT)
                .startsWith("application/json"),
            "Expected JSON Content-Type, got " + contentType);

        require(first.body().length > 0,
            "GET 200 expected content under this API contract");

        String etag = first.headers()
            .firstValue("ETag")
            .orElseThrow(() -> new AssertionError("Missing ETag"));

        HttpRequest conditional = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .header("If-None-Match", etag)
            .GET()
            .build();

        HttpResponse<byte[]> second = client.send(
            conditional, HttpResponse.BodyHandlers.ofByteArray());

        require(second.statusCode() == 304,
            "Expected 304 on unchanged fixture");
        require(second.body().length == 0,
            "304 must not contain response content");

        System.out.println("Actual protocol = " + second.version());
        System.out.println("GET 200 + 304 contract smoke: PASS");
    }
}
```

### 33.2. What This Code Checks and What It Misses

- Checks real `statusCode()` of both responses.
- Checks `Content-Type` and `ETag` per sample contract.
- Verifies `304` has no content.
- Keeps identical `Accept`/`Accept-Language` across both requests so it does not accidentally switch cache variants.
- Disables auto-redirects so intermediate statuses are never hidden.
- `HttpClient.Version.HTTP_2` is a preference; `response.version()` reports the **actual transfer version**.

It **does not yet fully check** JSON schema, property types, resource name/price, `Vary`, or CDN caching behavior. Moreover, the `304` test is stable only if the fixture **does not change between requests** and the endpoint implements conditional GET semantics per contract.

### 33.3. Why Use `byte[]`?

`BodyHandlers.ofByteArray()` enables verifying empty bodies by byte length without depending on Unicode character counts when checking content length. For large files, however, buffering the entire body in RAM should be avoided; use streaming/file handlers, byte limits, and checksums instead.

### 33.4. Distinguishing IOException from HTTP Error Status

`client.send(...)` may throw `IOException` on DNS/connect/TLS/reset/transfer failures, or `InterruptedException` when interrupted. Those are **not** HTTP status `500` returned by the server. An `HttpResponse` with `statusCode()==503` is a different case: an HTTP response was actually received.

## 34. Java: Checking 201/204/422 with Meaning-Bound Assertions

Examples below show how to write tests with the Java 17 client, **run only in isolated fixture environments** because the requests create/delete resources.

### 34.1. Creating an Order and Cross-Checking Location/Body

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class OrderCreateStatusDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass test baseURI");
        }

        String base = args[0].replaceAll("/+$", "");
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(base + "/v1/orders"))
            .timeout(Duration.ofSeconds(8))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", "test-order-run-unique-001")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"productId\":42,\"quantity\":2}"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 201) {
            throw new AssertionError(
                "Expected 201; got " + response.statusCode());
        }

        String location = response.headers()
            .firstValue("Location")
            .orElseThrow(() -> new AssertionError("Location missing"));

        URI resource = URI.create(base + "/v1/orders").resolve(location);

        if (!resource.getPath().matches("/v1/orders/[0-9]+")) {
            throw new AssertionError("Bad resource URI: " + resource);
        }

        // Use a JSON parser/schema validator in the next step to verify
        // response.id matches the ID in Location, status, and persisted data.

        System.out.println("Created URI = " + resource);
    }
}
```

Explanation:

- `Location` may be a relative reference or absolute URI; resolve against the **response target URI** per rules rather than forcing strings to start with `/v1` across all APIs.
- The example does not by itself prove the order persisted or validate JSON; add GET/DB fixture assertions.
- `Idempotency-Key` must be **unique per logical operation**, never reused across test runs if the server retains keys. The demo string illustrates syntax only.
- In real execution, check `Location` against same-origin/allowlist security policies before following automatically.
- For URIs with non-root path prefixes or queries, resolve URIs per contract; the regex fits only the illustrative API.

### 34.2. 204 Must Have No Content

```java
static void assert204NoContent(
        java.net.http.HttpResponse<byte[]> response) {
    if (response.statusCode() != 204) {
        throw new AssertionError("Expected 204");
    }
    if (response.body().length != 0) {
        throw new AssertionError("204 must not contain content");
    }
    if (response.headers().firstValue("Content-Length").isPresent()) {
        throw new AssertionError("204 must not send Content-Length");
    }
}
```

This is a bodyless-contract assertion helper; it does not send `DELETE` itself. Note that frameworks/test adapters may sanitize malformed responses before returning an `HttpResponse` object, so network-level/provider conformance tests are needed to verify strict raw framing.

### 34.3. 422 Must Have Consistent Error Type

```java
static void assert422Error(
        java.net.http.HttpResponse<String> response) {
    if (response.statusCode() != 422) {
        throw new AssertionError("Expected 422");
    }
    String mediaType = response.headers()
        .firstValue("Content-Type")
        .orElse("");
    if (!mediaType.toLowerCase(java.util.Locale.ROOT)
            .startsWith("application/problem+json")) {
        throw new AssertionError("Expected Problem Details media type");
    }
    // Parse JSON and check type/code/status with Jackson/JSON Schema,
    // do not use String.contains as a contract validator.
}
```

## 35. JUnit 5 + Spring MockMvc: Verifying Provider Semantics Without HTTP Network

Example based on **Spring Framework 6 / Spring Boot 3** with `org.springframework.test.web.servlet.MockMvc`, JUnit 5, and Jackson on the classpath. It tests **controller mapping, serialization, and response status** in a controlled environment; it **does not replace network/proxy/CDN/ALPN tests**.

### 35.1. Simple Lab Controller

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class StatusLabController {
    private static final String ETAG = "\"p42-v3\"";

    @GetMapping(
        value = "/v1/products/42",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<?> getProduct(
            @RequestHeader(value = "If-None-Match",
                           required = false) String ifNoneMatch) {
        if (ETAG.equals(ifNoneMatch)) {
            return ResponseEntity.status(304).eTag(ETAG).build();
        }

        return ResponseEntity.ok()
            .eTag(ETAG)
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "id", 42,
                "name", "Bút bi",
                "priceMinor", 15000,
                "currency", "VND",
                "available", true));
    }

    @PostMapping(
        value = "/v1/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<?> createOrder(
            @RequestBody Map<String, Object> request) {
        Object pid = request.get("productId");
        Object quantity = request.get("quantity");

        if (!(pid instanceof Integer)
                || !(quantity instanceof Integer)
                || ((Integer) pid) < 1
                || ((Integer) quantity) < 1
                || ((Integer) quantity) > 99) {

            return ResponseEntity.unprocessableEntity()
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of("code", "INVALID_ORDER"));
        }

        // Lab only: fixed ID and no database/idempotency.
        return ResponseEntity.created(
                URI.create("/v1/orders/9001"))
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "id", 9001,
                "productId", pid,
                "quantity", quantity,
                "status", "CREATED"));
    }

    @DeleteMapping("/v1/orders/9001")
    ResponseEntity<Void> deleteOrder() {
        return ResponseEntity.noContent().build();
    }
}
```

This is a **lab snippet** that does not cover every production contract:

- No auth, persistence, order state, or idempotency.
- `GET` covers only product #42 with no error representation for #404.
- Validation uses `Map` and simple type checks; production should use DTOs/Bean Validation/JSON Schema.
- Lab `422` uses JSON envelope `{"code":"INVALID_ORDER"}`, not Problem Details; tests must match the **format actually published by the lab**.
- Conditional `304` checks only one ETag; production tests need full HTTP precondition rules.
- Fixed ID `9001` keeps the test easy to follow; never do this in a real order-creation API.

### 35.2. Provider Tests with MockMvc

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class StatusLabContractTest {
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new StatusLabController())
        .build();

    @Test
    void get200HasProductRepresentation() throws Exception {
        mvc.perform(get("/v1/products/42")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(header().string("ETag", "\"p42-v3\""))
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$.priceMinor").value(15000))
            .andExpect(jsonPath("$.available").value(true));
    }

    @Test
    void matchingETagGets304WithoutBody() throws Exception {
        mvc.perform(get("/v1/products/42")
                .header("If-None-Match", "\"p42-v3\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string("ETag", "\"p42-v3\""))
            .andExpect(content().string(""));
    }

    @Test
    void create201HasLocationAndMatchingData() throws Exception {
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
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.status").value("CREATED"));
    }

    @Test
    void invalidQuantityReturns422WithError() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42,\"quantity\":0}"))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(jsonPath("$.code").value("INVALID_ORDER"));
    }

    @Test
    void delete204HasNoBody() throws Exception {
        mvc.perform(delete("/v1/orders/9001"))
            .andExpect(status().isNoContent())
            .andExpect(content().string(""));
    }

    @Test
    void methodNotAllowedMustHaveAllow() throws Exception {
        mvc.perform(put("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists("Allow"));
    }
}
```

### 35.3. Test Scope Must Be Stated Clearly

`MockMvcBuilders.standaloneSetup` primarily tests controllers plus minimal MVC infrastructure. It does not run security filter chains, real reverse proxies, TLS/ALPN, or databases unless explicitly wired. Use `@WebMvcTest` or `@SpringBootTest`/embedded servers/provider verification when broader scope is needed.

Some mapping/exception-handler behaviors depend on Spring version/config; the code above **illustrates test structure** and does not replace real projects having security, problem detail formatters, and global exception handling.

## 36. Using Jackson to Verify Bodies Instead of Comparing Raw JSON Strings

Assertion example for a product body (requires Jackson Databind dependency, not included in standard JDK):

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class ProductResponseAssertions {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    static void assertProduct(String json, long expectedId)
            throws Exception {
        JsonNode root = MAPPER.readTree(json);

        if (!root.isObject()) {
            throw new AssertionError("Expected JSON object");
        }
        if (!root.path("id").isIntegralNumber()
                || root.path("id").longValue() != expectedId) {
            throw new AssertionError("Wrong id");
        }
        if (!root.path("name").isTextual()
                || root.path("name").textValue().isBlank()) {
            throw new AssertionError("Missing/invalid name");
        }
        if (!root.path("priceMinor").isIntegralNumber()
                || root.path("priceMinor").longValue() < 0) {
            throw new AssertionError("Invalid priceMinor");
        }
        if (!root.path("currency").isTextual()) {
            throw new AssertionError("Invalid currency");
        }
        if (!root.path("available").isBoolean()) {
            throw new AssertionError("Invalid availability");
        }
    }
}
```

### 36.1. Prefer JSON Schema for Full Schema Coverage

The code above is intentionally concise and does not validate every possible condition such as currency enums, unknown fields, numeric overflows, or pricing policies. JSON Schema Draft 2020-12 can express required/types/minimum/enums/nested objects; OpenAPI 3.1 can describe responses per status.

### 36.2. A Schema-Valid Response Can Still Be Business-Wrong

`{"id":43,"name":"...","priceMinor":15000}` may satisfy the schema yet mismatch the target `GET /products/42`. Contract tests should check the **semantic invariant** `body.id == requestedId` alongside validators/schemas.

### 36.3. Non-JSON Content Responses

`206` returns binary ranges, `200` downloads PDFs or SSE events; do not force them through a JSON parser. Test media types, byte lengths/content-ranges, checksums, or stream event framing per contract.

## 37. Testing Async, Range, and Streaming Across Layers

### 37.1. Async Job `202`

```text
Test 1 - Submission:
  POST /exports → 202, jobId PENDING, tracking URI

Test 2 - Progress:
  GET /jobs/{id} → 200, state RUNNING, valid progress

Test 3 - Completion:
  GET /jobs/{id} → 200, state SUCCEEDED, result URI exists

Test 4 - Failure:
  Job actually fails → state FAILED, meaningful error code

Test 5 - Idempotency:
  Retrying same logical submission does not multiply jobs outside policy
```

Do not force every job to finish within a fixed number of milliseconds; use deterministic worker/test hooks or bounded eventual assertions to avoid flakiness.

### 37.2. Partial Download `206`

```text
Fixture:
  representation bytes = "hello world!"
  total length = 12

GET Range: bytes=0-4
  expect 206
  Content-Range: bytes 0-4/12
  content bytes = "hello"

GET Range: bytes=6-11
  expect 206
  Content-Range: bytes 6-11/12
  content bytes = "world!"

GET Range: bytes=999-1000
  expect 416 if unsatisfiable with supported range semantics
```

If the server applies `Content-Encoding` or transforms responses, define range semantics over the **selected representation**. Never assume characters/UTF-8 code points correspond to byte range boundaries.

### 37.3. Large/Truncated Downloads

Lab tests can intentionally close an upstream stream midway to verify the client:

- Does not record the file as complete.
- Does not cache an incomplete representation as a fresh success.
- Does not treat `200` headers as sufficient proof.
- Supports resume/range/retry if allowed by contract and method.
- Bounds buffers/threads and does not leak response streams.

## 38. Compatibility and CI: Status Is Part of the API Contract

A provider changes code:

`POST /orders` previously returned `201` + `Location`, and the new version returns `200` + the same body. **This can be a breaking change** if consumers rely on `201`/Location to detect a newly created resource.

| Change | Can break because |
| --- | --- |
| `201` → `200` when contract requires create semantics | Client fails to recognize resource creation |
| `202` → `200` before job finishes | Client misinterprets outcome |
| `204` → `200` + JSON | Consumer expects empty response |
| `304` → `200` full body | Cache behavior/performance changes, conditional contract |
| `404` → `200` + error envelope | Monitoring/client error handling |
| `409` → `422` for same stock conflict | Consumer branches on error semantics |
| `503` → socket close with no response | Error classification/retry differs |
| Error `type`/code changed | Machine-readable client parser |
| `Content-Type` changed from JSON to text | Client parsing |
| `Location` removed | Client cannot resolve created resource |
| `Retry-After` changed to unparseable format | Rate-limit recovery |
| Added optional JSON field | Can break strict consumers; policy decides |

### 38.1. Suggested CI Workflow

```mermaid
flowchart TD
    PR["Pull request: API code/spec"] --> Spec["Lint OpenAPI/JSON Schema"]
    Spec --> Diff["Diff status/field/schema contract"]
    Diff --> Unit["Provider unit + controller tests"]
    Unit --> Integration["HTTP integration tests with fixtures"]
    Integration --> Consumer["Verify consumer interactions"]
    Consumer --> Gateway["Proxy/cache/redirect/transport tests where relevant"]
    Gateway --> Gate{"Regression or breaking change?"}
    Gate -->|"Yes"| Fail["Fail or require migration/version plan"]
    Gate -->|"No"| Deploy["Staged deploy + observability"]
```

- Test fixtures must be isolated and restorable.
- Never use production IDs/credentials.
- Use deterministic clocks/ETags/resource versions or appropriate setup hooks.
- Never let flaky test retries hide contract bugs.
- Gateways/CDNs need separate integration suites when status/data can be transformed.
- Consumer-driven verification must run against the **real provider implementation**, not only mocks.

### 38.2. Testing Status Without Side-Effect Verification Is Insufficient

For POST/PUT/DELETE, status is a statement about an operation, so test the final state:

```text
Given: order #9001 is CREATED
When: DELETE /v1/orders/9001
Then:
  HTTP 204
  response content absent
  GET/query state no longer active per contract
  repeated DELETE causes no unintended new side effects
```

If the system uses soft delete or asynchronous cancellation, adjust the invariant to match the specific contract.

## 39. Observability: Knowing Who Emitted Status and Whether Body Completed

An illustrative trace:

```text
trace_id:           demo-47
client_method:      GET
request_target:     /v1/products/42
client_http:        h3
edge_cache:         MISS
edge_upstream_http: h2
gateway_upstream:   HTTP/1.1
origin_status:      (none: timed out)
gateway_status:     504
client_status:      504
body_complete:      true
error_type:         UPSTREAM_TIMEOUT
```

This shows the **gateway returned `504`**, while the origin did not necessarily return an HTTP status. Another trace showing origin `200`, gateway body truncation, and client transfer failure must not be treated as equivalent.

### 39.1. Metrics to Categorize

| Group | Observations |
| --- | --- |
| HTTP status | Status code/class per route/method/hop |
| Contract validation | Invalid schema, missing required fields, status-body mismatch |
| Representation | Content-Type, Content-Encoding, body bytes, completeness |
| Cache | HIT/MISS/revalidation, ETag/Vary variants |
| Redirect | Count/targets/statuses of each hop |
| Timeouts | Pool acquire/connect/TLS/response/read/total |
| Protocol | H1/H2/H3 per hop, RST_STREAM, GOAWAY, QUIC close |
| Async work | Submission vs final job state |
| Business | Commit/no-commit, conflicts, idempotency dedup |
| Security | 401/403/404 concealment, sensitive-data leakage checks |

### 39.2. Do Not Log Raw Bodies Just to "Debug Thoroughly"

Especially for orders/payments/logins, bodies/cookies/Authorization can hold PII and secrets. Prefer machine-readable error types, safe correlation IDs, schema validation outcomes, and redaction. Never share `curl --verbose` logs publicly with API tokens inside.

## 40. Playbook: When a Client Reports "Right Status Yet Wrong Result"

1. Record the exact method and **target URI** (path/query/authority).
2. Identify authentication/authorization and fixture resource state.
3. Check request `Content-Type`, `Accept`, language/coding, and body schema.
4. Was there a real final HTTP response, or a network/protocol error?
5. Does the status code/class match **scenario + contract**?
6. Were there informational `1xx` responses before the final response?
7. Did auto-following a redirect chain hide an initial `3xx`?
8. Is the response **permitted** to carry content (`HEAD`/`204`/`205`/`304`)?
9. Do `Content-Type`/`Content-Encoding` match actual representation bytes?
10. Did the body arrive completely, or was there a truncated stream/reset?
11. Does the body parse and satisfy JSON Schema/domain invariants?
12. Does `Location` on `201`/`3xx` point to the right resource/authority?
13. Do `ETag`/`Vary`/`304` match the right cache variant?
14. Did `If-Match`/`412` prevent lost updates?
15. Do `Range`/`206`/`416` match byte offsets/content lengths?
16. Does `401` include an appropriate `WWW-Authenticate`, and `405` include an accurate `Allow`?
17. Do `429`/`503` include valid `Retry-After` if published by the API?
18. Which hop generated `500`/`502`/`503`/`504`; did the request reach origin?
19. For write methods, was outcome/commit safely reconciled before retrying?
20. Did error payloads leak secrets, PII, or stack traces?
21. Did caching, parallel fixtures, stale ETags, or clocks skew the test?
22. Were regression tests and compatibility checks added before deployment?

### 40.1. General Decision Tree

```mermaid
flowchart TD
    A["Consumer reports wrong response"] --> B{"Final HTTP status present?"}
    B -->|"No"| N["DNS/TCP/TLS/QUIC/timeout/stream error"]
    B -->|"Yes"| C{"Status valid per contract + fixture?"}
    C -->|"No"| S["Wrong status mapping / auth / routing / state"]
    C -->|"Yes"| D{"Response content permitted?"}
    D -->|"No"| E{"Actual body empty?"}
    E -->|"No"| F["Violates no-content semantics"]
    D -->|"Yes"| G{"Media type/encoding/body complete?"}
    G -->|"No"| H["Framing/truncation/content coding"]
    G -->|"Yes"| I{"Schema and business invariants valid?"}
    I -->|"No"| J["Representation/side-effect regression"]
    I -->|"Yes"| K["Check cache/redirect/race/consumer assumptions"]
    E -->|"Yes"| K
```

## 41. Common Misconceptions

- **"Status `200` is enough to mark an API test passing."** False. Content, schema, and state still matter.
- **"Every `2xx` means the operation completed."** False; `202` means merely accepted.
- **"`201` always mandates Location on every API."** Not an absolute HTTP mandate, though it can be required by contract.
- **"`201` + JSON ID proves DB persistence."** Insufficient when testing business invariants.
- **"`202` means the job already finished."** False.
- **"`204` should return `{}` to make parsing easier."** False; `204` has no content.
- **"`204` needs Content-Length: 0."** False; `Content-Length` must not be sent on `204`.
- **"`205` is an HTTP status for deleting records."** False; it concerns resetting document views.
- **"`206` always returns the whole file."** False; it is partial content.
- **"Range uses character positions."** False; byte ranges are byte offsets of the selected representation.
- **"`207` guarantees every item succeeded."** False; per-resource statuses may differ.
- **"`103` is a final response."** False, informational.
- **"`304` redirects to a new URL."** False, cache validation.
- **"`304` needs to resend the JSON body."** False, no response content.
- **"`HEAD` returns a body like GET."** False.
- **"Empty collections must return 404."** Not required; depends on resource contract.
- **"Status `400` always means business validation."** No; 400 is broad, 422 depends on policy.
- **"`422` is mandatory for every invalid quantity."** False; the contract decides.
- **"`401` and `403` mean the same thing."** False; authentication vs forbidden semantics.
- **"`401` does not need WWW-Authenticate."** False.
- **"`404` asserts the resource permanently does not exist."** False.
- **"`405` does not need Allow."** False.
- **"`406` means request JSON failed to parse."** False, response negotiation.
- **"`415` means client cannot accept JSON."** False, request media type/content coding support.
- **"`409` always means the same as `412`."** False, conflict vs failed conditional precondition.
- **"`428` means the ETag is stale."** No; 428 requires a precondition.
- **"Idle TCP close must produce HTTP 408."** False.
- **"`429` must always carry Retry-After on every API."** No; if present, parse properly.
- **"Retry-After proves POST retries are safe."** False.
- **"`502` means the Java controller returned 502."** Not necessarily; a gateway can emit it.
- **"`504` is a browser DNS error."** False; gateway timeout semantics differ from raw network failures.
- **"`503` proves a write did not commit."** False.
- **"Problem Details status in body overrides HTTP status."** False.
- **"Every error must return Problem Details."** Not mandatory if the API does not use that format.
- **"Error detail English text must match character-for-character."** Usually avoid when localized.
- **"Successful JSON parse means valid schema."** False.
- **"Content-Type must preserve exact casing over HTTP/2."** False; H2 field names are lowercase.
- **"Content-Encoding gzip is HPACK."** False; HPACK compresses H2 headers.
- **"Content-Length equals Java String.length."** False; length counts octets and content coding.
- **"`200` headers arriving means file download finished."** False.
- **"SDK `status=0` is an HTTP status."** False.
- **"API `/v1` means HTTP/1.1 is in use."** False.
- **"HTTP/3 uses Connection: keep-alive like H1."** False.
- **"With a gateway, statuses come from origin."** Uncertain; could come from edge/cache/gateway.
- **"Auto-following redirects and testing final 200 is enough."** Insufficient for redirect semantics.
- **"Retrying POST after reset is always safe."** False; origin may already have committed.
- **"A test hardcoding order ID proves resource creation."** Unreliable.
- **"Running tests against production data is always more stable."** False; causes flakiness and risk.

## 42. Self-Check Exercises

**Scenario A.** `GET /products/42` returns `200` yet body is `{"id":43}`. Is right status enough to pass?

**Scenario B.** Order creation POST returns `201`, yet the contract requires `Location` and that field is missing. Test result?

**Scenario C.** Another API uses POST for a non-resource-creating action and returns `200`. Does this automatically violate HTTP?

**Scenario D.** Submitting a job returns `202` and state `PENDING`. Can the job be marked "finished running"?

**Scenario E.** `GET /jobs/47` returns `200`, body `{"state":"FAILED"}`. How do HTTP GET and business job outcomes differ?

**Scenario F.** DELETE returns `204` yet the body contains a `\n` character. Valid?

**Scenario G.** A `204` response has `Content-Length: 0`. Does this follow HTTP semantics?

**Scenario H.** `205` is used on a successful POST. May the provider send a JSON reset-instruction body?

**Scenario I.** GET sends `Range: bytes=0-4` against fixture bytes `hello world!`. If the server supports ranges and returns `206`, what must `Content-Range`/body be?

**Scenario J.** A client requests an unsatisfiable byte range on a 12-byte file. What might status/`Content-Range` be?

**Scenario K.** A `207` response contains one `404` item. Can you declare the whole batch completely successful just because 207 is 2xx?

**Scenario L.** A client receives `100 Continue` before sending the body. Is the operation finished?

**Scenario M.** A client receives `103 Early Hints`. Can this be treated as the GET's final status?

**Scenario N.** `GET /products?filter=unknown` returns `200` with an empty list. Must it return `404`?

**Scenario O.** `HEAD /products/42` returns `200`, `Content-Length: 100`, yet no body. Can this be valid?

**Scenario P.** A `304` response sends a JSON representation. What should the test do?

**Scenario Q.** `If-None-Match` matches the current ETag and the representation is unchanged. What does status `304` mean?

**Scenario R.** A test receives `304` even though the fixture ETag changed between requests. Should you immediately conclude the origin is broken?

**Scenario S.** `POST /orders` has JSON cut off mid-object. Which status does the sample API expect?

**Scenario T.** Valid JSON with `quantity=0`; the sample API specifies `422`. Provider returns `400`. Does it pass the contract?

**Scenario U.** User lacks a token when GETting an order and server returns `401`. Besides status, which field must be checked?

**Scenario V.** User B has a valid token yet lacks permission to view A's order. Why might `403` or concealment `404` be chosen?

**Scenario W.** Does `404` mean the product will never exist in the future?

**Scenario X.** Unsupported method on a resource receives `405` without `Allow`. Conclusion?

**Scenario Y.** Client requests `Accept: application/xml`, provider supports only JSON, and contract uses `406`. Provider returns `200` JSON. Where is the bug?

**Scenario Z.** POST request sends `Content-Type: text/plain` to a JSON-only endpoint. Which status fits?

**Scenario AA.** Out-of-stock is specified as `409`; provider returns `201` and still creates the order. How many contract failures occurred?

**Scenario AB.** `If-Match` with an old ETag, yet provider still updates and returns `200`. What bug is this?

**Scenario AC.** API requires a precondition on updates; client omits `If-Match`. What does `428` mean?

**Scenario AD.** LB closes an idle TCP connection without an HTTP response. Should the client log HTTP 408?

**Scenario AE.** Request body is oversized yet headers are small. Why is `413` better than `431`?

**Scenario AF.** Gateway returns `429` with `Retry-After: 15`. Does retrying POST after 15 seconds guarantee no duplicate side effects?

**Scenario AG.** Provider returns `503` during maintenance. What else must be tested if the API uses `Retry-After`?

**Scenario AH.** Browser receives HTTP `504`, while origin logs show no `504`. Why might this happen?

**Scenario AI.** Provider returns `502` from the gateway. Can you automatically claim an origin code bug?

**Scenario AJ.** Real HTTP response is `422`, yet Problem Details JSON has `"status":200`. Does the test pass?

**Scenario AK.** An API does not use RFC 9457 and instead uses a custom error envelope. Must all errors switch to Problem Details?

**Scenario AL.** Error JSON has `"detail":"...stack trace..."` containing a password. Is status `500` valid enough?

**Scenario AM.** Body `{"priceMinor":"15000"}` parses as JSON yet contract specifies integer. Does it pass?

**Scenario AN.** A `200` response has `Content-Encoding: gzip`, and a client test treats raw body bytes as UTF-8 JSON. Where is the bug?

**Scenario AO.** Response has `Content-Length=100000` yet receives 40000 bytes before TCP reset. Does this count as download success?

**Scenario AP.** An HTTP/2 response has `:status=200` followed by `RST_STREAM` before `END_STREAM`. Is the body complete?

**Scenario AQ.** An HTTP/3 download has 200 headers yet the QUIC stream resets before FIN. Success?

**Scenario AR.** Browser sees H3 response `504`, while Java origin uses H1. Is there a protocol contradiction?

**Scenario AS.** API route `/v1/orders` runs over HTTP/2. Has the API upgraded to version 2?

**Scenario AT.** `curl` exits 0 when the server returns `422`. Why can a test checking only exit codes be wrong?

**Scenario AU.** `curl --location` follows `303` and finally gets `200`. To check the initial `303`, what must you do?

**Scenario AV.** `307` after POST is followed by the client using GET. Does this obey semantics?

**Scenario AW.** `POST` committed yet response was lost; client wants to retry. What is needed to avoid duplicate orders?

**Scenario AX.** Test demands order ID always equals 9001. ID 9002 was properly created. Which side has the bug?

**Scenario AY.** `200` response has a schema-valid body yet `Content-Type: text/plain` while the contract requires JSON. Does it pass?

**Scenario AZ.** Product returns `200` yet `Vary` is omitted even though representation changes by `Accept-Language` and a shared cache stores variants. What is the risk?

**Scenario BA.** Conditional GET returns `304` empty body; a client test demands a JSON object. Which side is wrong?

**Scenario BB.** Controller MockMvc tests pass, yet CDN cache returns products in the wrong language. What testing is missing?

### Suggested Answers

1. **A:** No. `body.id` does not match target resource; status is right yet semantic invariant fails.
2. **B:** Fails the sample API contract; `Location` is published as required.
3. **C:** Does not automatically violate HTTP. POST need not create a resource; status depends on operation semantics.
4. **D:** No. 202 means accepted, not guaranteed completion.
5. **E:** GET on job resource succeeded (HTTP 200), yet the business job FAILED per body.
6. **F:** No. 204 must have no response content, not even one newline byte.
7. **G:** No. 204 must not send `Content-Length`.
8. **H:** No. 205 produces no response content per semantics.
9. **I:** `206`, `Content-Range: bytes 0-4/12`, content `hello` (5 bytes).
10. **J:** `416` with `Content-Range: bytes */12` for appropriate unsatisfiable byte ranges.
11. **K:** No. `207` carries per-resource results; read the representation per extension.
12. **L:** No. 100 is provisional; wait for final response.
13. **M:** No. 103 is informational only.
14. **N:** No. An empty collection can return 200 if resource/query are valid.
15. **O:** Yes. HEAD has no content; `Content-Length` may describe the corresponding GET per rules.
16. **P:** Fail. 304 must contain no response content.
17. **Q:** Cache may reuse stored representation per validator/HTTP caching rules.
18. **R:** Not yet. Check fixture/validator/representation version at evaluation time.
19. **S:** `400` per sample contract for invalid JSON syntax.
20. **T:** No. API published 422 for out-of-range quantity; provider mapped differently.
21. **U:** `WWW-Authenticate` challenge and no sensitive data leakage.
22. **V:** Security policy may choose 403 or 404 to conceal existence; must be consistent and leak-free.
23. **W:** No. 404 does not assert permanent absence; 410 has different semantics.
24. **X:** Fail. 405 requires an `Allow` field.
25. **Y:** Provider violated the published content negotiation contract.
26. **Z:** `415 Unsupported Media Type` fits.
27. **AA:** Wrong status mapping and unwanted side effect; body/data/business invariants must also be checked.
28. **AB:** Violates conditional requests; stale `If-Match` must not overwrite, typically 412.
29. **AC:** `428` states the provider requires a precondition on the request; distinct from failed precondition 412.
30. **AD:** No. TCP close does not synthesize HTTP 408.
31. **AE:** 413 concerns oversized request content; 431 concerns oversized request fields.
32. **AF:** No. `Retry-After` is a hint; POST needs idempotency/reconciliation.
33. **AG:** Valid syntax (seconds or date), policy/backoff, and response/error semantics.
34. **AH:** Gateway may emit 504 on upstream timeout while origin never returned 504.
35. **AI:** No. Gateway responses can stem from upstream/network/protocol issues; trace each hop.
36. **AJ:** Fail. Problem body status contradicts real HTTP status.
37. **AK:** No. Problem Details is a standard format; APIs may use custom envelopes.
38. **AL:** No. Leaking passwords/stack traces is a security regression.
39. **AM:** No. JSON parsed cleanly yet schema type string differs from integer.
40. **AN:** Must decompress/decode `Content-Encoding` properly before parsing JSON representation.
41. **AO:** No. Transfer incomplete, `Content-Length` mismatch.
42. **AP:** Not yet. Status headers do not prove `END_STREAM`/body completion.
43. **AQ:** No. QUIC stream reset before completion.
44. **AR:** No. Version is per hop: browser h3→edge, origin h1.
45. **AS:** No. `/v1` is API path version; HTTP/2 is protocol version.
46. **AT:** Curl can exit 0 because network transfer succeeded despite HTTP 4xx; inspect `http_code`.
47. **AU:** Disable auto-follow or record the redirect chain and inspect intermediate 303/Location.
48. **AV:** No. `307`/`308` preserve method/body when followed.
49. **AW:** Server-backed idempotency key or outcome verification before retry; bounded attempts.
50. **AX:** Test overfit dynamic ID; check shape/Location/resource state.
51. **AY:** No. Response `Content-Type` field violates contract.
52. **AZ:** Cache may mix language variants and return wrong data; verify Vary/key consistency.
53. **BA:** The test is wrong. 304 has no response content; caches merge stored representations.
54. **BB:** Missing gateway/CDN cache/content-negotiation integration tests.

## 43. Standards References

| Document | Topic |
| --- | --- |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | Status codes, methods, content, preconditions, negotiation, redirects/ranges |
| [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) | `304`, ETag, validators, Vary, freshness |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | Message framing, Content-Length, chunked, connection close |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | `:status`, DATA, END_STREAM, errors/streams |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | HTTP status on QUIC request streams, framing/FIN |
| [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) | `application/problem+json` and problem members |
| [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) | `428`, `429`, `431` |
| [RFC 4918 — WebDAV](https://www.rfc-editor.org/rfc/rfc4918) | `207 Multi-Status` and WebDAV response semantics |
| [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html) | Operation responses, headers, schemas, content |
| [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) | Schema validation of response representations |

RFCs define protocol semantics; **business state expectations and JSON examples must follow the specific API contract**. Java/Spring/curl examples must be checked against your actual dependency versions and test environment. STEP 6 performs a separate technical QA pass; citing standards references does not substitute for runtime conformance verification.

---

**Remember:** **HTTP status and response data must tell the same story about the request that occurred.** `200` does not by itself prove the body matches the schema; `201` signifies resource creation and requires verifying ID/Location/state per contract; `202` means merely **accepted for processing**, not job completion; `204`/`205` and `304` carry no response content; `206` is valid only when partial bytes and range metadata align. `401` needs an appropriate authentication challenge, `405` needs `Allow`, `409` differs from `412`, `429` differs from `503`, and `502`/`504` may be emitted by gateways. On failures, inspect **real HTTP status, response fields, media type/encoding, JSON schema, validator/cache/redirect semantics, body completion, and business side effects**; never lump DNS/TLS/TCP/QUIC failures into fake HTTP statuses. Run provider verification with stable fixtures, check consumer assumptions and compatibility in CI, and especially **never retry POST blindly** when a transaction may already have committed.
