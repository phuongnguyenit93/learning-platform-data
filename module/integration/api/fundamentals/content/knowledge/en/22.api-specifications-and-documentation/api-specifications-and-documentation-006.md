# Writing Success, Error, Boundary, and Multi-Step Interaction Examples

An API doc page listing only endpoint names, field tables, and a **200 OK** response is insufficient for safe integration. When writing real clients, implementers need to know **what to send**, **what counts as success**, **which errors require fixing data**, **which errors can be retried**, **what null vs omitted fields mean**, and **what states emerge across multiple consecutive calls**.

For instance, **POST /v1/orders** docs showing only "Create order" and **201** fail to answer: which error fires when an item is out of stock, whether sending the command twice creates two orders, how ETag works on edits, whether a **pending** order counts as paid, or how the client recovers when the server commits yet the connection drops.

In the **Specifications and Documentation for Integration** chapter of the **INTEGRATION_API_FUNDAMENTALS** module, an API is treated as a **communication contract between systems**. This lesson teaches how to write examples that are **protocol-accurate**, **semantically faithful**, and detailed enough for client developers, QA teams, and operations teams to rely on. We use a hypothetical order management API, extending it to pagination, conditional updates, asynchronous jobs, and webhooks.

## 1. Documentation Examples Are Part of the Contract, Not Just UI Garnish

An **API example** is a concrete scenario comprising inputs, responses, or expected state progressions. It answers things hard to see in a standalone schema:

- **How to invoke:** method, path, query params, headers, media type, authentication, and body.
- **Valid inputs:** required fields, allowed choices, data units, bounds, and defaults.
- **Outcomes:** HTTP status, `Location`, `ETag`, metadata, structured errors, and business effects.
- **Exceptions:** which requests are rejected, what triggers errors, and what callers should do.
- **Sequencing:** across multiple steps, when to capture IDs/ETags, when to wait, and when to proceed.
- **Recoverability:** retries, idempotency, uncertain outcomes after timeouts, status checks, and duplicate events.

A strong example is both **technically runnable** once placeholders are replaced and **never misleads clients into assuming non-existent guarantees**. If docs say "HTTP 202 means the report is ready" while background workers are still running, that is not a phrasing flaw—it is a **contract violation**.

### 1.1. Four Minimum Example Categories

| Example category | Question answered | Illustration |
| --- | --- | --- |
| **Happy path** | What outcome does a valid request reach? | Create order returns `201`, `GET` returns created order |
| **Error path** | How are failures detected and handled by callers? | Negative quantity returns `422`; unauthorized returns `403` |
| **Edge cases** | How do boundaries between similar values behave? | Missing field differs from `null`; empty page differs from error |
| **Multi-step workflow** | How do calls chain together? | Create order → read ETag → confirm → track payment |

Writing only happy paths suffices for a quick demo, not for **error handling and data integrity**. Conversely, listing dozens of error codes without one complete working flow leaves newcomers lost.

### 1.2. Distinguishing Examples, Schemas, and Tests

| Artifact | Role |
| --- | --- |
| **Schema** | Defines accepted data shapes, types, requiredness, enums, patterns, and expressible relations |
| **Example** | Shows one contextual case with concrete values and expectations |
| **Specification/contract** | Combines routes, protocol, schemas, semantics, security, errors, limits, and versioning |
| **Contract test** | Verifies implementation or client complies with testable expectations |
| **Integration test** | Verifies real components cooperate across state, permissions, databases, and dependencies |

A syntactically valid JSON example **does not prove the endpoint works**. A valid schema **does not prove** side effects like avoiding duplicate payments. Examples bridge prose descriptions, contract design, and automated tests.

## 2. Establish a Shared Context Before Writing Examples

Suppose **Order API** serves multiple organizations. Every example below is a **hypothetical contract for learning**, not a live provider endpoint:

| Item | Illustrative convention |
| --- | --- |
| Base URL | **https://api.example.test** |
| Interface version | **v1** in path |
| Caller identity | Bearer access token from authentication system |
| Tenant boundary | Server resolves tenant from verified identity/permissions, never trusting a self-declared tenant ID |
| Monetary unit | **amount_minor_units** as integer in currency's smallest unit (e.g., VND = đồng) |
| Timestamps | RFC 3339 with explicit timezone, e.g., **2026-11-27T08:00:00Z** |
| Create order | **POST /v1/orders** with `Idempotency-Key` |
| Read & update order | **GET/PATCH /v1/orders/{order_id}**; PATCH uses `If-Match` |
| List orders | **GET /v1/orders?status=...&limit=...&cursor=...** |
| Create export | **POST /v1/order-exports**, returns `202` and operation ID |
| Receive webhook | **POST /v1/webhooks/payments**, signature verified per provider |

Examples use synthetic IDs like **ord_901**, **sku_101**, **op_501**, and tenant **org_sun**; tokens, signatures, and URLs are unreachable placeholders. IDs never act as secrets or proof of authorization.

### 2.1. Minimal Data Model

An order may be represented as:

~~~json
{
  "id": "ord_901",
  "status": "draft",
  "currency": "VND",
  "total_amount_minor_units": 500000,
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2,
      "unit_price_minor_units": 250000
    }
  ],
  "shipping_note": null,
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

Decisions real docs must make explicit:

- What enum values does **status** have, can it expand later, and which transitions are valid?
- What positive integer range bounds **quantity**?
- **total_amount_minor_units** is calculated by the server from authoritative prices, not taken from the client body.
- **shipping_note: null** means no note is present; **do not treat `null` as identical to every other value**.
- Within what scope is **order_id** unique, how long does it live, and can it ever be reused?
- Is an empty **items** array valid in `draft` status?

### 2.2. Label "Valid," "Invalid," and "Preconditions" Explicitly

Every sample should capture three elements:

1. **Precondition:** e.g., item is in stock, user has create permission, order is `draft`.
2. **Action:** concrete request (or sequence of requests for workflows).
3. **Expectation:** status, body, headers, resulting state, and side effects that **must not** occur.

If an error example omits preconditions, readers cannot tell whether the error stems from bad input, permissions, or a state conflict. If an example says only "400 Bad Request," clients do not know which field to fix or whether retrying helps.

## 3. Writing Actionable Happy Paths

A strong happy path runs from a **complete request** to a **complete response**, then explains **state meaning** and next steps.

### 3.1. Order Creation Example: POST and `201 Created`

**Preconditions:** caller is authenticated and permitted to create orders in the active tenant; product **sku_101** is valid with sufficient stock; the API enforces idempotency per key for the same intent.

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: create-order-client42-001
Content-Type: application/json
Accept: application/json

{
  "currency": "VND",
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2
    }
  ],
  "shipping_note": "Deliver at reception desk"
}
~~~

The server looks up authoritative prices and creates the order. Illustrative response:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_901
Content-Type: application/json
ETag: "order-ord_901-r1"
Cache-Control: no-store

{
  "id": "ord_901",
  "status": "draft",
  "currency": "VND",
  "total_amount_minor_units": 500000,
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2,
      "unit_price_minor_units": 250000
    }
  ],
  "shipping_note": "Deliver at reception desk",
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

**Valid conclusion:** order resource **ord_901** has been created under this POST's semantics and can be read at `Location` while authorized. **Invalid conclusion:** the order is already paid or shipped. `status: draft` indicates downstream steps are not yet complete.

Documentation annotations:

| Detail | Meaning for caller |
| --- | --- |
| **201 Created** | Resource created per endpoint contract |
| **Location** | URI usable for GET/status reads |
| **ETag** | Server-issued validator supporting conditional requests |
| **Idempotency-Key** | Client keeps unchanged when retrying same intent; server avoids duplicate orders per published policy |
| **status: draft** | Workflow not yet confirmed/completed |
| **total_amount_minor_units** | Server-computed total in stated currency and units |

Docs must specify **idempotency record retention** and behavior when a key matches with a different body. Never imply "reusing a key forever prevents duplicates" if records expire after a bounded window.

### 3.2. Retrieving the Resource: GET and `200 OK`

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_901-r1"
Cache-Control: no-store

{
  "id": "ord_901",
  "status": "draft",
  "currency": "VND",
  "total_amount_minor_units": 500000,
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2,
      "unit_price_minor_units": 250000
    }
  ],
  "shipping_note": "Deliver at reception desk",
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

Repeating the body across both responses is **intentional**: learners see that POST returns the created resource while GET retrieves it independently by URI. If your system returns only **id** on creation, adjust the example accordingly instead of assuming `201` must always return the full representation.

### 3.3. Why Isolated JSON Snippets Are Insufficient

Seeing only:

~~~json
{"id":"ord_901","status":"draft"}
~~~

leaves clients unsure whether it is a request or response, from which endpoint, after what action, where tokens go, what HTTP status applies, or whether `ETag` and `Location` exist. Short JSON snippets work when illustrating **a single field**, whereas **primary integration examples** should show full HTTP requests and responses (or equivalent cURL/SDK calls) with preconditions and outcomes.

## 4. Writing Error Examples That Explain Cause and Remediation

An error section should go far beyond **400** and **500**. Different errors demand different actions: fix input, re-authenticate, request permissions, reload state, wait for quota, or investigate uncertain outcomes. The goal is enabling clients to **make safe decisions**, not merely display an error banner.

### 4.1. Use a Consistent Error Structure

This example API uses **Problem Details** modeled on RFC 9457 with media type **application/problem+json**. Standard properties include **type**, **title**, **status**, **detail**, and **instance**; fields like **code**, **invalid_params**, and **request_id** are contract-specific extensions.

Validation error example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "One or more values failed order creation constraints.",
  "invalid_params": [
    {
      "name": "items[0].quantity",
      "reason": "MUST_BE_POSITIVE_INTEGER"
    }
  ],
  "request_id": "req_1001"
}
~~~

**`422`** fits when request syntax is understood yet instructions cannot be processed under defined semantics. Another API may choose **`400`** for validation errors; what matters is **consistent conventions**, concrete error definitions, and examples for each failure class callers must handle.

**Do not treat example `type` URIs as live docs**: URLs here are placeholders on an illustrative domain; in production, they should resolve to published error descriptions per your documentation policy.

### 4.2. Essential Error Matrix for Creating and Updating Orders

| Condition | Typical HTTP status | Illustrative app code | What should the caller do? |
| --- | --- | --- | --- |
| Invalid JSON syntax | **400 Bad Request** | `MALFORMED_JSON` | Fix serialization before resending |
| Valid JSON, negative quantity | **422 Unprocessable Content** | `VALIDATION_FAILED` | Fix data; do not retry unchanged |
| Missing or expired token | **401 Unauthorized** | `AUTHENTICATION_REQUIRED` | Authenticate/refresh token via valid flow |
| Valid token, lacks permission | **403 Forbidden** | `PERMISSION_DENIED` | Do not retry with same privileges; request access |
| Resource missing within allowed scope | **404 Not Found** | `ORDER_NOT_FOUND` | Check ID and permissions; do not probe other IDs |
| Order confirmed, edit forbidden by rule | **409 Conflict** | `ORDER_STATE_CONFLICT` | Read current state and decide next step |
| Stale `If-Match` | **412 Precondition Failed** | `PRECONDITION_FAILED` | GET latest ETag and reconsider patch |
| Old `Idempotency-Key` with different payload | **409 Conflict** per contract | `IDEMPOTENCY_KEY_REUSED` | Mint new key for new intent; never overwrite old intent |
| Rate limit exceeded | **429 Too Many Requests** | `RATE_LIMITED` | Honor `Retry-After`/backoff |
| Payload exceeds limit | **413 Content Too Large** | `PAYLOAD_TOO_LARGE` | Split batch or shrink body; do not retry unchanged |
| Service temporarily unavailable | **503 Service Unavailable** | `SERVICE_UNAVAILABLE` | Bounded retry; protect writes with idempotency |
| Gateway timed out waiting on upstream | **504 Gateway Timeout** | May lack JSON code | Never assume uncommitted; look up or retry same key |

This is not a rigid lookup table forced on every API. HTTP codes carry specific meanings; pick them based on the actual failure, not merely business error names. Remember gateway/proxy errors may return **empty or non-JSON bodies**, requiring safe client fallbacks.

### 4.3. Malformed JSON vs Business Rule Error Examples

**Malformed JSON** fails at parsing:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"items":[{"product_id":"sku_101","quantity":2},]}
~~~

This body is **intentionally invalid** due to the trailing comma; never put it in OpenAPI's "valid request examples." Illustrative response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Malformed JSON",
  "status": 400,
  "code": "MALFORMED_JSON"
}
~~~

**Valid JSON violating a business rule:** `quantity` equals 0:

~~~json
{
  "currency": "VND",
  "items": [
    {"product_id": "sku_101", "quantity": 0}
  ]
}
~~~

When the contract requires positive integers, the server returns **`422`** with **`invalid_params`**. Docs should explicitly state **value bounds and types**, not just show one invalid case.

### 4.4. Authentication Examples: `401` vs `403`

Suppose a request omits the access token:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

Response under Bearer authentication:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/authentication",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

**`401`** includes a **`WWW-Authenticate`** challenge per HTTP authentication semantics. If the token is valid yet the caller lacks permission to view the order, **`403`** is appropriate. In multi-tenant APIs, servers may return **`404`** for out-of-scope resources to avoid disclosing existence per policy; docs must never accidentally confirm whether another tenant's order exists.

Insufficient permissions example:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Forbidden",
  "status": 403,
  "code": "PERMISSION_DENIED",
  "detail": "Not authorized to perform the requested action."
}
~~~

Security error examples **must never include real bearer tokens, other tenants' account names, internal rules, or stack traces**.

### 4.5. Recoverable Conflict and Precondition Examples

Suppose an order moved to **confirmed**, yet the caller tries editing `shipping_note`, which the contract allows only in `draft`:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "detail": "Shipping notes can only be edited while the order is in draft status.",
  "current_state": "confirmed"
}
~~~

By contrast, when the caller supplies an **`If-Match`** from an older representation after another request updated the resource:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Precondition failed",
  "status": 412,
  "code": "STALE_ORDER_VERSION",
  "detail": "The order has changed since you last retrieved it."
}
~~~

**`409`** above signals a conflict with **business state**; **`412`** signals a failed HTTP precondition. Never swap the two arbitrarily when the contract specifies `If-Match`. **`If-Match`** must be compared against the current representation of the **target URI** using strong ETag comparison.

### 4.6. `429` and `503` Examples: Wait, Without Guaranteeing Success

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
~~~

**`Retry-After: 10`** specifies **seconds** under HTTP, not an exact completion guarantee. A **`503`** response may also carry `Retry-After`. For all retries, clients need **deadlines, max attempts, backoff/jitter, and idempotency protection for writes**. A POST returning `503` may already have triggered external side effects before failing; never mint a new `Idempotency-Key` blindly.

### 4.7. Every Error Example Needs a "Side Effects" Note

If an unauthorized request fails at the authorization gate, docs can state **no order was created**. For a **`504` after payment provider timeout**, never write "no charge occurred" unless the server can prove it—state **uncertain status and the reconciliation path** instead.

Helpful structure:

| Documentation attribute | Example |
| --- | --- |
| Error trigger | Order no longer `draft` during PATCH |
| HTTP status | `409 Conflict` |
| Error code | `ORDER_STATE_CONFLICT` |
| Any side effects? | Rejected request did not modify `shipping_note` |
| Is retrying unchanged useful? | No, unless state/parameters change |
| Recovery path | `GET` current order and re-evaluate action |

This allows developers to write error handling without guessing from error titles.

## 5. Writing Edge-Case Examples: Similar Values, Different Meanings

**Edge cases** are not only huge integers or long strings. In APIs, most integration bugs stem from misinterpreting **missing fields** vs **`null`**, **`0`** vs **omitted**, **empty arrays** vs **errors**, or **timestamps** without time zones.

### 5.1. Distinguishing Missing, `null`, Empty String, and Meaningful Values

Suppose order creation has an optional **shipping_note** field. An example contract might define:

| Input form | JSON example | Meaning under illustrative contract |
| --- | --- | --- |
| **Omitted field** | **{}** | No note supplied; server defaults to **`null`** |
| **null** | **{"shipping_note":null}** | No note |
| **Empty string** | **{"shipping_note":""}** | Invalid, because if present, a note must contain content |
| **Whitespace-only string** | **{"shipping_note":"   "}** | Invalid if empty after trimming |
| **Valid string** | **{"shipping_note":"Leave at reception"}** | Stored after length validation |
| **Wrong type** | **{"shipping_note":42}** | Validation error; never implicitly coerced to string |

**No HTTP/JSON standard forces every API to equate missing with `null`.** This table is a **contract convention to publish**. Another API might forbid `null` on creation or treat `""` as clearing content; whichever rule you pick must align across schemas and examples.

### 5.2. Missing vs `null` Is Especially Critical in PATCH

With **application/merge-patch+json** (JSON Merge Patch, RFC 7396), specific semantics apply:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-ord_901-r1"

{
  "shipping_note": "Leave at back entrance"
}
~~~

`shipping_note` updates to the new string; **unspecified fields remain unchanged** per Merge Patch rules.

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-ord_901-r1"

{
  "shipping_note": null
}
~~~

In **JSON Merge Patch**, a member with value `null` means **delete that member** from the target JSON document. If your API domain model represents "no note" as `null`, document how member removal maps to stored state. This differs from custom PATCH JSON payloads where `null` may carry custom semantics.

**Never assume PUT, JSON Merge Patch, and JSON Patch behave identically.** PUT replaces the representation per contract, while JSON Merge Patch and JSON Patch (RFC 6902) express mutations completely differently. Match examples strictly to supported **`Content-Type`**s.

### 5.3. Zero, Negatives, Decimals, and Bounds

Suppose **quantity** must be an integer from 1 to 999:

| Input | Valid? | Explanation |
| --- | --- | --- |
| **1** | Yes | Lowest valid boundary |
| **999** | Yes | Highest valid boundary |
| **0** | No | Outside positive domain |
| **-1** | No | Negative quantity |
| **1.5** | No | Not an integer |
| **"2"** | No under strict contract | String, not a JSON number |
| **null** | No | Required field; `null` rejected |
| **1000** | No | Exceeds upper limit |
| Missing **quantity** | No | Missing required field |

Include examples **just below and at the threshold** instead of testing only extreme numbers: `0` and `1`, `999` and `1000` prove exact bounds. For monetary values, use **integer minor units** or documented decimal strings to prevent floating-point drift. **Never assume all languages represent arbitrary large JSON numbers accurately.**

### 5.4. Currencies, Decimals, and Units

Two payloads:

~~~json
{
  "amount_minor_units": 500000,
  "currency": "VND"
}
~~~

~~~json
{
  "amount_minor_units": 500000,
  "currency": "USD"
}
~~~

hold the same integer yet represent **completely different monetary amounts**. Minor unit scaling depends on currency and contract rules. If an API uses **`amount_minor_units`**, document units, rounding, exchange-rate sources (if any), currency constraints, and which system holds authority to calculate totals.

If an API accepts a payment amount, validate permissions, caps, state, and final totals against an authoritative source. Swapping currency in an example without adjusting unit meaning creates a **wrong example**, even if the JSON validates.

### 5.5. Unicode Strings, Whitespace, and Length

These inputs can yield different results:

~~~json
{
  "shipping_note": "Deliver to Ms. Hanh – Floor 12"
}
~~~

~~~json
{
  "shipping_note": " Deliver to Ms. Hanh – Floor 12 "
}
~~~

Documentation must state: **whether whitespace is trimmed**, whether limits count UTF-8 bytes, Unicode scalar/code points, or grapheme clusters, whether Unicode normalization runs, and whether GET returns the value verbatim. If the docs say "200 characters" while the backend checks **200 UTF-8 bytes**, Vietnamese diacritics can be rejected earlier than expected. Never write an ambiguous "maxLength 200 characters" when the implementation measures bytes.

Avoid stripping Vietnamese accents, emojis, or non-ASCII characters just to simplify examples. Testing with Unicode catches encoding, serialization, and length bugs early.

### 5.6. Timestamps and Time Zones

An unambiguous instant:

~~~json
{
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

Differs from:

~~~json
{
  "created_at": "2026-11-27T08:00:00"
}
~~~

The second string omits timezone/offset here, inviting differing interpretations across clients. If the contract mandates **RFC 3339 timestamps with offsets**, document that and show **`Z`** or **`+07:00`** consistently. If a field is a **local calendar date** (e.g., **`2026-11-27`** for delivery date), never treat it as a UTC instant.

Boundary cases to include:

- Valid timestamp with explicit offset, e.g., **2026-11-27T15:00:00+07:00**.
- Boundary values on query ranges; state **inclusive/exclusive** bounds for `from` and `to`.
- **`from > to`** must return a defined error or documented handling.
- Non-existent calendar dates, malformed times, and fractional-second precision handling.
- Avoid relying on client or server local timezones for business date ranges.

### 5.7. Unknown Fields and Unrecognized Enums

Suppose the service adds a new order status **awaiting_manual_review**. If the contract defines `status` as a closed enum:

~~~text
draft | confirmed | cancelled
~~~

clients may crash on the new value. If the contract permits extensible enums, provide a caller-side pattern:

~~~text
switch status:
  draft: allow draft actions
  confirmed: display confirmed
  cancelled: display cancelled
  otherwise: display "Verifying status"
             and never assume paid or shipped
~~~

This is **pseudocode**. Never map unknown statuses by default to **confirmed** or **paid**. Where money or permissions are involved, unknown states must trigger conservative, observable handling.

Similarly, a response adding a field:

~~~json
{
  "id": "ord_901",
  "status": "draft",
  "new_optional_field": "sample"
}
~~~

remains compatible when contracts permit extensions and clients ignore unknown fields. Yet if clients use closed schemas with **`additionalProperties: false`**, evaluate additions under version policy rather than assuming "adding fields is always safe."

## 6. Pagination and Empty Result Set Examples

A list endpoint should provide examples for at least **first page**, **next page**, **final page**, and **zero matching records**. An empty response **is not automatically an error**.

### 6.1. First Page with `next_cursor`

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "data": [
    {"id": "ord_101", "status": "confirmed"},
    {"id": "ord_102", "status": "confirmed"}
  ],
  "meta": {
    "limit": 2,
    "next_cursor": "cursor-for-next-page",
    "has_more": true
  }
}
~~~

### 6.2. Next Page and Final Page

~~~http
GET /v1/orders?status=confirmed&limit=2&cursor=cursor-for-next-page HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"id": "ord_103", "status": "confirmed"}
  ],
  "meta": {
    "limit": 2,
    "next_cursor": null,
    "has_more": false
  }
}
~~~

**`next_cursor`** here is an opaque placeholder; clients must never decode, increment, concatenate, or forge cursors. **`has_more: false`** reflects the current query under consistency rules, not a guarantee that the database will never receive new orders later.

### 6.3. No Results Is Not `404`

~~~http
GET /v1/orders?status=cancelled&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [],
  "meta": {
    "limit": 2,
    "next_cursor": null,
    "has_more": false
  }
}
~~~

Returning **`200` with an empty array** fits when **the collection endpoint exists** yet filters match no items. This differs from **`GET /v1/orders/ord_unknown`**, which returns `404` because that specific **resource by ID** is missing or unauthorized.

### 6.4. Pagination and Filtering Boundaries

| Scenario | What docs must clarify |
| --- | --- |
| **`limit`** omitted | Default and maximum values |
| **`limit=0`** | Rejected or special behavior? |
| **`limit` above max** | `400` error or server clamps to max? |
| Expired cursor | Which error code; can traversal restart from page 1? |
| Changing filter/sort with old cursor | Rejected or cursor binds old filter? |
| Items added/deleted between pages | Consistency guarantees; can duplicates/skips occur? |
| Total record count | Exact, estimated, or omitted? |
| Tenant/permissions changed | Does cursor stay valid; are permissions re-filtered? |

Never assume **`data.length < limit`** means pagination finished if the API can emit short pages; rely on **`has_more`/`next_cursor`** per contract. Examples should mirror real policy so clients do not stop prematurely.

## 7. Multi-Step Workflow Examples: Create, Read, Update, and Resolve Conflicts

Users rarely call POST once and stop. Typically they retrieve resources, update notes, submit confirmations, collide with concurrent editors, and handle **changing ETags**. Workflow examples connect isolated endpoints into **ordered, stateful progressions**.

### 7.1. Sequence Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    C->>A: POST /v1/orders, Idempotency-Key K
    A-->>C: 201 Created, Location + ETag r1
    C->>A: GET /v1/orders/ord_901
    A-->>C: 200 OK, status draft, ETag r1
    C->>A: PATCH /v1/orders/ord_901, If-Match r1
    A-->>C: 200 OK, ETag r2
    C->>A: POST /v1/orders/ord_901/confirm
    A-->>C: 202 Accepted, operation op_201
    C->>A: GET /v1/operations/op_201
    A-->>C: 200 OK, status running
    C->>A: GET /v1/operations/op_201
    A-->>C: 200 OK, status succeeded
~~~

This diagram shows **one illustrative contract**: confirmation can be synchronous or asynchronous by domain, and `/confirm` is not a mandatory HTTP convention. What matters is **each arrow has an explicit response and meaning**, never conflating "confirmation submitted" with "order confirmed."

### 7.2. Step 1: Create Order and Save State for Subsequent Calls

After POST succeeds, the client keeps:

~~~json
{
  "order_id": "ord_901",
  "order_uri": "/v1/orders/ord_901",
  "etag": "\"order-ord_901-r1\"",
  "status": "draft"
}
~~~

This is **illustrative client state**, not necessarily an API payload. The ETag quotes are escaped in JSON because HTTP ETag strings include surrounding quotes; clients must store the exact validator string returned by the server rather than fabricating or incrementing revisions from `r1` to `r2`.

### 7.3. Step 2: Update Note with a Conditional Request

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
If-Match: "order-ord_901-r1"
Content-Type: application/merge-patch+json

{
  "shipping_note": "Deliver to accounting department"
}
~~~

~~~http
HTTP/1.1 200 OK
ETag: "order-ord_901-r2"
Content-Type: application/json

{
  "id": "ord_901",
  "status": "draft",
  "shipping_note": "Deliver to accounting department"
}
~~~

**Conclusion:** PATCH updated the representation matching the target URI's `If-Match` precondition. From here on, the client uses the **new ETag** for future conditional mutations. Never assume changing one field leaves the ETag unchanged when the server updated the representation.

### 7.4. Step 3: Another Client Updates First

Suppose two staff members read the order at revision `r2`. Staff A edits the note first, advancing ETag to `r3`. Staff B submits using `r2`:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "order-ord_901-r2"
Content-Type: application/merge-patch+json

{
  "shipping_note": "Leave at front gate"
}
~~~

Server:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Precondition failed",
  "status": 412,
  "code": "STALE_ORDER_VERSION"
}
~~~

**The client must not blindly fetch `r3` and replay its old edit**, as that overwrites Staff A's valid update. Recovery steps:

1. `GET` the resource again within authorized scope.
2. Display/compare the latest value against the user's intended edit.
3. If still appropriate, submit a new PATCH with the **current ETag**.
4. If status has moved to `confirmed`, respect rules forbidding edits.

This illustrates **optimistic concurrency**, not API contract versioning (`v1`/`v2`). ETags validate representations and do not equate to release versions or database schema migrations.

### 7.5. Step 4: Confirm Order, Completing Asynchronously

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: confirm-order-ord901-001
Content-Type: application/json

{}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_201
Content-Type: application/json
Retry-After: 3

{
  "operation_id": "op_201",
  "kind": "order.confirm",
  "status": "queued",
  "order_id": "ord_901"
}
~~~

**`202` means the confirm operation was accepted for processing**, not that the order is confirmed. If confirmation triggers payment or stock holds, publish idempotency and lost-connection recovery rules.

When polling:

~~~http
GET /v1/operations/op_201 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_201",
  "kind": "order.confirm",
  "status": "succeeded",
  "result": {
    "order_id": "ord_901",
    "order_status": "confirmed"
  }
}
~~~

Here **HTTP `200`** confirms only that reading the operation succeeded, while **`status: succeeded`** confirms the job reached its contract-defined terminal success state. If the business operation fails, `GET` operation may still return **HTTP `200`** with **`status: failed`** and a structured **`error`**.

### 7.6. Docs Must Specify Valid Ordering and Repeatable Operations

| Current state | Action | Expected outcome |
| --- | --- | --- |
| **draft** | PATCH `shipping_note` with current ETag | Succeeds; returns new ETag |
| **draft** | First POST confirm | Creates/accepts confirmation operation |
| **queued/running** | Repeat POST confirm with same `Idempotency-Key` | Returns same operation/status per policy; no duplicate run |
| **confirmed** | PATCH field editable only in `draft` | `409` or documented state error |
| **confirmed** | POST confirm again with different key | Specific behavior: conflict error or idempotent result per contract |
| **cancelled** | POST confirm | Rejected if transition forbidden |

Never promise "POST confirm is always idempotent" merely because it confirms an action. Clarify how the server handles **same intent, same key, and current state** alongside downstream side effects.

## 8. Asynchronous Task Examples: `202`, Operation Status, and Final Output

When an export job takes several minutes, writing only:

~~~text
POST /v1/order-exports -> 202
~~~

is inadequate. Clients need to know **when an ID arrives, where to check status, what to do on failure, and how long results remain downloadable**.

### 8.1. Step 1: Create Export

~~~http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: export-orders-orgsun-20261127-01
Content-Type: application/json

{
  "from": "2026-11-01",
  "to": "2026-11-27",
  "format": "csv"
}
~~~

This example assumes **`from`** and **`to`** are tenant-local calendar dates, **both inclusive** per published policy. Real APIs must define timezone, max range length, export permissions, and concurrent job limits.

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_501
Retry-After: 5
Content-Type: application/json

{
  "operation_id": "op_501",
  "kind": "orders.export",
  "status": "queued",
  "submitted_at": "2026-11-27T08:05:00Z"
}
~~~

**Confirmation point to publish:** this example assumes the operation is durably persisted before returning `202`. HTTP `202` by itself mandates no specific database; the provider must define its durability guarantees explicitly.

### 8.2. Step 2: Operation In Progress

~~~http
GET /v1/operations/op_501 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "running",
  "progress": {
    "phase": "collecting_data"
  },
  "updated_at": "2026-11-27T08:06:00Z"
}
~~~

**Do not fabricate progress percentages** if the system cannot measure them accurately. A **`phase`** field is far more useful than an arbitrary `87%`.

### 8.3. Step 3a: Export Succeeded

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "succeeded",
  "completed_at": "2026-11-27T08:08:00Z",
  "result": {
    "file_id": "file_501",
    "download_url": "/v1/order-exports/file_501/download",
    "expires_at": "2026-12-04T08:08:00Z"
  }
}
~~~

A **`result` download URL** must enforce tenant and actor permissions. **`expires_at`** illustrates file download availability; if signed URLs expire sooner than file retention, explain how to request a fresh link. Also document CSV format, encoding, column schema, max size, and empty-file handling.

### 8.4. Step 3b: Export Failed After `202`

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "failed",
  "completed_at": "2026-11-27T08:07:00Z",
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Unable to retrieve source data for export."
  }
}
~~~

**Important example:** HTTP `200` on **`GET` operation** can carry **`failed` business status**. Never write client instructions saying "if GET returns 200, report the export is ready." Always inspect **`operation.status`**.

### 8.5. Step 3c: Connection Lost and Outcome Uncertain

If POST committed the operation yet the `202` response was lost on the network, the client can **retry with the same `Idempotency-Key` and input** if supported by the published contract. Never create a new job with a new key solely due to timeout.

If `GET` operation times out, the client keeps **`op_501`** and retries within its deadline/backoff budget. **A `GET` request timeout does not mean the export job failed.** The caller can report "pending verification, checking again" and retain the operation ID for recovery.

### 8.6. Docs Must Cover the Full Operation Lifecycle

| Question | What documentation must decide |
| --- | --- |
| Where is `202` durably stored? | Acceptance point and crash recoverability |
| Valid statuses? | `queued`, `running`, `succeeded`, `failed`, `cancelled`, and any others |
| Which states are terminal? | Terminal state list, retry or transition rules |
| Can it be cancelled? | Cancelling a request vs cancelling completed work; races at commit |
| How often to poll? | Recommended interval, rate limits, `Retry-After` if used per contract |
| How long do operation IDs live? | Retention window and error after expiration |
| How long do result files live? | Download URL permissions and distinct file expiry |
| Are same-key retries allowed? | TTL, payload comparison, response for existing key |
| Can jobs partially succeed? | Partial summaries/results and matching terminal status |

## 9. Webhook Examples: Event Delivery, Acknowledgment, and Deduplication

A webhook is a **two-system interaction sequence**, not merely a JSON event payload. Examples must show **who sends, who receives, how signatures verify, what ACK means, and how duplicate deliveries are handled**.

### 9.1. Roles and Preconditions

In this example, **Payment Provider** emits events when payments confirm. **Merchant Receiver** is the merchant's callback endpoint.

Preconditions:

- Merchant registered the webhook endpoint via an authorized workflow.
- Both sides agreed on a signature verification profile; the receiver stores keys/public keys securely.
- Payment IDs bind authoritatively to orders and tenants.
- Receiver maintains a **durable inbox/event ID store** and worker for business processing.

### 9.2. Valid Event Request

~~~http
POST /v1/webhooks/payments HTTP/1.1
Host: merchant.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: <signature-placeholder>

{
  "id": "evt_901",
  "type": "payment.succeeded",
  "created_at": "2026-11-27T08:02:00Z",
  "data": {
    "payment_id": "pay_901",
    "order_id": "ord_901",
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

**These headers and body illustrate one webhook profile**, not a universal standard across all providers. HMAC/signature verification may cover raw body bytes, timestamp, method, path, or a canonical string per provider docs. Receivers cannot verify **`signature-placeholder`**, and placeholders must never be treated as real credentials.

### 9.3. Receiver Verifies, Persists Durably, Then Returns ACK

~~~mermaid
sequenceDiagram
    participant P as Payment Provider
    participant R as Merchant Webhook Receiver
    participant I as Event Inbox
    participant W as Worker
    participant O as Order Database
    P->>R: POST evt_901 + signature
    R->>R: Verify signature/raw body/timestamp
    R->>I: Claim event_id and persist verified payload
    I-->>R: Durable commit succeeded
    R-->>P: 204 No Content (ACK delivery)
    W->>I: Read unprocessed evt_901
    W->>O: Verify payment, order, tenant and transition state
    O-->>W: Commit succeeded
    W->>I: Mark processed and record outcome
~~~

Response sent to provider:

~~~http
HTTP/1.1 204 No Content
~~~

Under this illustrative contract, **`204` ACK** means the receiver **verified and durably accepted the event**, not that invoices were sent or every downstream system updated. If the inbox store is unavailable, never return `204` and drop the event; return an error response matching the provider's retry policy.

### 9.4. Valid Duplicate Event

Suppose the provider missed the `204` due to a network drop and resends **`evt_901`**. The receiver verifies the new delivery's signature and sees the event ID already recorded in the inbox:

~~~text
Stored Event ID:  evt_901
New Delivery:     evt_901
Outcome:          Do not execute business side effects a second time
Response:         ACK per provider contract, usually 2xx when valid event was already received
~~~

Deduplication keys should bind **provider identity + event ID** (plus tenant/endpoint where appropriate). Never record an event ID into the inbox **before verifying authenticity**, as attackers could pre-claim IDs and block legitimate events. Beyond event dedup, invoice or loyalty updates need **invariants and idempotency** to avoid double side effects across crashes.

### 9.5. Authentic Event Failing Business Rules

Suppose a `payment.succeeded` event carries a valid signature, yet `order_id` does not exist in the expected tenant or the amount mismatches internal records. The receiver can **quarantine the event for investigation**, never blindly marking the order paid solely because the signature passed.

Documentation must distinguish:

| Outcome | At which layer? | Handling |
| --- | --- | --- |
| Invalid signature | Transport/proof verification | Reject delivery; do not persist as verified event |
| Valid signature, inbox saved | Delivery acceptance | ACK per contract; process asynchronously |
| Duplicate already stored | Deduplication | Skip duplicate side effects; ACK per provider contract |
| Verified event missing resource | Business reconciliation | Log discrepancy, reconcile, or DLQ per policy |
| Out-of-order event vs newer state | State transition | Never overwrite newer state with older state |
| Worker crashes before marking processed | Recoverability | Safe retry via idempotency/transactions |

**The HTTP status returned to the provider and the merchant's internal order status are two distinct outcomes.** Good webhook docs make both sides understand that separation.

## 10. Timeout and Retry Examples: Never Assume Zero Side Effects

A scenario easily missed when testing only happy paths: the server created the resource, yet **the response was lost on the network**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant D as Database
    C->>A: POST /orders, Idempotency-Key K
    A->>D: Create ord_901 + record K in transaction
    D-->>A: COMMIT succeeded
    Note over A,C: 201 response never reaches client
    C--xA: Network timeout
    C->>A: Retry POST, same K and same payload
    A->>D: Look up K, find ord_901 already created
    A-->>C: Return result/URI of original intent per policy
~~~

If the client assumes "timeout means failure" and retries with a **new `Idempotency-Key`**, the server can create a **second order**. Docs need dedicated examples:

| Event | What should the client do? |
| --- | --- |
| POST response lost, commit unknown | Retry with same key and payload if supported, or look up by client reference |
| Same key with changed quantity or item | Not a retry of the same intent; server rejects per policy |
| POST returns `409` key mismatch | Never edit bodies to match another intent blindly |
| Operation already `running` | Track operation ID; do not submit a new job |
| Payment Provider timeout after possible charge | Use provider idempotency/reconciliation; never charge again blindly |

### 10.1. Same Key with Different Payload Example

Initially the client created:

~~~json
{
  "currency": "VND",
  "items": [
    {"product_id": "sku_101", "quantity": 2}
  ]
}
~~~

If the same **`Idempotency-Key`** is resent with quantity **3**, the server can return:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key reused",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "The key has already been used for a different business intent."
}
~~~

**`409` is an illustrative API convention**; there is no single mandatory HTTP status across all idempotency designs. The contract must state which fields form the payload fingerprint, key scoping (client/tenant/operation), and retention duration.

### 10.2. Document "Windows of Uncertainty"

Do not simply write "on timeout, retry." Describe:

1. **Failure before server accepts:** nothing may have been created, though clients cannot prove that from a network drop alone.
2. **Failure after commit before response:** business effect occurred; needs idempotency/lookup.
3. **Failure in multi-service workflows:** step 1 may have succeeded while step 2 is uncertain; may require **`payment_unknown`**, **`compensating`**, or reconciliation states.
4. **Failure on callbacks:** sender may retry; receiver must prevent duplicate processing.

Documentation omitting these windows leads clients to build retry loops that lose money or duplicate data.

## 11. Batch Examples: All-or-Nothing vs Partial Success

A batch request can execute as **one atomic unit** or as **independent items**. Docs must clarify this choice, because **`200 OK`** on a batch does not automatically mean every item succeeded.

### 11.1. All-or-Nothing Batch Example

~~~http
POST /v1/order-imports/validate-and-apply HTTP/1.1
Content-Type: application/json

{
  "items": [
    {"client_ref": "A", "product_id": "sku_101", "quantity": 2},
    {"client_ref": "B", "product_id": "sku_102", "quantity": -1}
  ]
}
~~~

Under an **all-or-nothing** contract, B's negative quantity prevents **any item from being applied**:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/batch-invalid",
  "title": "Batch cannot be applied",
  "status": 422,
  "code": "BATCH_VALIDATION_FAILED",
  "invalid_items": [
    {"client_ref": "B", "field": "quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
~~~

**Additional expectation:** neither A nor B is committed. Pre-write validation alone does not guarantee atomicity if state can shift before commit; the implementation requires a transaction boundary or equivalent mechanism.

### 11.2. Partial Success Batch Example

When items are independent and the contract supports partial success:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {
      "client_ref": "A",
      "status": "created",
      "id": "imported_101"
    },
    {
      "client_ref": "B",
      "status": "rejected",
      "code": "MUST_BE_POSITIVE"
    }
  ],
  "summary": {
    "created": 1,
    "rejected": 1
  }
}
~~~

Here **HTTP `200`** means the server processed the batch and returned a per-item report; clients must inspect **`results`** for each element. Another HTTP status can be chosen per contract. **`207 Multi-Status`** comes from WebDAV and is not mandatory for batch APIs.

### 11.3. Retrying After Partial Success

If a client reads the summary and resends the entire batch:

- Already-created item A can be duplicated without stable **`client_ref`/idempotency** and deduplication rules.
- Item B can be fixed to a valid quantity and submitted as a **new intent**.
- Docs must define how **batch ID**, **item ID**, **`client_ref`**, **idempotency keys**, and stored outcomes relate.

For batches whose elements depend on each other (e.g., updating subtotal and tax on one invoice), partial success breaks invariants even when items look technically independent. **Examples must reflect legitimate independent business units**, not just showcase a tidy status.

## 12. Embedding Examples into OpenAPI in a Structured Way

A helpful OpenAPI spec does more than list schemas and status codes. It places examples **directly on request bodies, parameters, and response media types** so doc renderers, SDK generators, and contract validators find exact samples per operation.

### 12.1. Distinguishing `schema`, `example`, and `examples` in OpenAPI

In OpenAPI 3.1, a Media Type Object may contain **`example`** or **`examples`** (never both in the same location). **`examples`** maps example names to Example Objects or Reference Objects. For schema-backed content, example values must **conform to both the schema and contract semantics**.

Example showing two valid inputs:

~~~yaml
content:
  application/json:
    schema:
      $ref: "#/components/schemas/OrderCreate"
    examples:
      withNote:
        summary: Order with note
        value:
          currency: VND
          items:
            - product_id: sku_101
              quantity: 2
          shipping_note: Leave at reception desk
      withoutNote:
        summary: No note supplied
        value:
          currency: VND
          items:
            - product_id: sku_101
              quantity: 1
~~~

**`withoutNote`** omits `shipping_note`, demonstrating that **an optional field can be absent**. If the schema permits `null`, add a third example with **`shipping_note: null`**. Never place **`quantity: -1`** inside an operation's **valid request examples** if the schema enforces `minimum: 1`; document invalid inputs in the error section or negative test fixtures.

### 12.2. Minimal Yet Complete OpenAPI 3.1 Example

The snippet below uses **OpenAPI 3.1.0** for an order-creation POST, including a security scheme, two valid request examples, a success response, and error responses. URLs and resources are illustrative:

~~~yaml
openapi: 3.1.0
info:
  title: Example Order API
  version: 1.0.0
  description: Illustrative API for learning contract design.
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order in draft status
      description: >
        Client preserves Idempotency-Key when retrying the same intent.
        201 confirms only order creation; it does not mean payment completed.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Unique key for a caller's single order-creation intent.
          schema:
            type: string
            minLength: 1
            maxLength: 120
          example: create-order-client42-001
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/OrderCreate"
            examples:
              standard:
                summary: Create order with note
                value:
                  currency: VND
                  items:
                    - product_id: sku_101
                      quantity: 2
                  shipping_note: Deliver at reception desk
              noNote:
                summary: Create order without note
                value:
                  currency: VND
                  items:
                    - product_id: sku_101
                      quantity: 1
      responses:
        "201":
          description: Order created in draft status.
          headers:
            Location:
              description: URI of the created resource.
              schema:
                type: string
              example: /v1/orders/ord_901
            ETag:
              description: Validator for the new representation.
              schema:
                type: string
              example: '"order-ord_901-r1"'
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              examples:
                created:
                  value:
                    id: ord_901
                    status: draft
                    currency: VND
                    total_amount_minor_units: 500000
                    items:
                      - product_id: sku_101
                        quantity: 2
                        unit_price_minor_units: 250000
                    shipping_note: Deliver at reception desk
                    created_at: "2026-11-27T08:00:00Z"
        "422":
          description: Syntactically valid request with invalid data.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
              examples:
                invalidQuantity:
                  summary: Invalid quantity
                  value:
                    type: https://api.example.test/problems/validation
                    title: Request validation failed
                    status: 422
                    code: VALIDATION_FAILED
                    invalid_params:
                      - name: "items[0].quantity"
                        reason: MUST_BE_POSITIVE_INTEGER
        "409":
          description: Idempotency-Key reused for a different intent.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
              examples:
                keyMismatch:
                  value:
                    type: https://api.example.test/problems/idempotency-key-reused
                    title: Idempotency key reused
                    status: 409
                    code: IDEMPOTENCY_KEY_REUSED
        "401":
          description: Missing or invalid authentication credentials.
          headers:
            WWW-Authenticate:
              schema:
                type: string
              example: Bearer realm="orders"
        "429":
          description: Request rate limit exceeded.
          headers:
            Retry-After:
              schema:
                type: string
              example: "10"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderCreate:
      type: object
      additionalProperties: false
      required:
        - currency
        - items
      properties:
        currency:
          type: string
          enum: [VND]
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            additionalProperties: false
            required: [product_id, quantity]
            properties:
              product_id:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
                maximum: 999
        shipping_note:
          type: [string, "null"]
          maxLength: 200
    Order:
      type: object
      required:
        - id
        - status
        - currency
        - total_amount_minor_units
        - items
        - shipping_note
        - created_at
      properties:
        id:
          type: string
        status:
          type: string
          enum: [draft, confirmed, cancelled]
        currency:
          type: string
        total_amount_minor_units:
          type: integer
          minimum: 0
        items:
          type: array
          items:
            type: object
            required: [product_id, quantity, unit_price_minor_units]
            properties:
              product_id:
                type: string
              quantity:
                type: integer
              unit_price_minor_units:
                type: integer
                minimum: 0
        shipping_note:
          type: [string, "null"]
        created_at:
          type: string
          format: date-time
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        invalid_params:
          type: array
          items:
            type: object
            properties:
              name:
                type: string
              reason:
                type: string
~~~

**Note:** this spec describes only **part** of the illustrative API. Business rules such as "no duplicates on retry," "authorized tenant," or "server-calculated pricing" cannot be proved by JSON Schema alone. They require **`description`, application behavior, and contract/integration tests**. **`info.version: 1.0.0`** is the governed API documentation version, distinct from the specification format **`openapi: 3.1.0`** and server build numbers.

### 12.3. OpenAPI 3.1 and `null` Values

In OpenAPI 3.1 schemas built on JSON Schema, write:

~~~yaml
shipping_note:
  type: [string, "null"]
~~~

to accept either a string or `null`. **`required`** is orthogonal: a field can be **optional yet non-nullable**, or **required yet nullable**. Never use a vague label like "optional/nullable" while glossing over these two dimensions in examples.

OpenAPI 3.0 uses its own syntax for nullable fields; **never blindly copy `nullable: true` across spec versions** without verifying tool support.

### 12.4. Keep Negative Examples Alongside Schemas Without Violating Valid Examples

An invalid request with `quantity` **`-1`** is great for teaching validation, yet attaching it under `requestBody.examples` of an operation requiring `minimum: 1` causes linters to flag a **schema-example mismatch**. Better approaches:

- Place invalid payloads inside **negative test case descriptions** or error guides.
- Attach **`422`** error responses with `Example Object` bodies conforming to the error schema.
- Keep separate test fixtures for **invalid inputs**, labeled with `expected_status`.
- If a contract genuinely permits a shape that runtime business rules reject dynamically, clearly explain that boundary beyond schema.

Never **weaken a schema** just so a negative example passes validation. Schemas must reflect the true valid contract, while negative tests assert rejection.

### 12.5. Do Not Paste Raw cURL Everywhere While Neglecting Structured Specs

Copyable cURL snippets without schemas, error codes, or security requirements fail SDK generators and validators. Conversely, a complete OpenAPI file without multi-step workflows frustrates human readers. Both complement each other:

| Format | Best suited for |
| --- | --- |
| **OpenAPI operation/parameter/schema/examples** | Rendering docs, linting, SDKs, schema-based contract testing |
| **Tutorial-style guides** | Explaining why and when to call, prerequisites, workflows |
| **HTTP/cURL examples** | Copying, testing step by step, inspecting headers |
| **Sequence diagrams** | Grasping request order, responses, and state transitions |
| **Error decision tables** | Implementing client error handling |
| **Test fixtures and assertions** | Keeping docs aligned with implementation across releases |

## 13. Turning Examples into Controlled Interactive Walkthroughs

Integrators often want to test requests in a terminal, Postman, Insomnia, or a generated SDK. **Executable examples** must supply sequence, environment variables, and verification steps—never encouraging pasting live secrets or mutating production data just to experiment.

### 13.1. Preparing Sandbox, Credentials, and Test Data

Before any cURL snippet, documentation should state:

1. Use the verified **sandbox/staging base URL**; never send learning write requests to production.
2. Use **test credentials** with least-privilege scope.
3. Ensure **`sku_101`** exists in the test catalog, priced at 250,000 VND with sufficient stock.
4. Ensure the client holds **`orders:create`** in the test tenant, if scopes apply.
5. Provide a way to clean up test data or reset sandbox state between runs.
6. Clarify that tokens, IDs, and signatures in docs are **placeholders**, not usable secrets.

POSIX shell terminal example:

~~~bash
# Run only against an authorized test environment endpoint and token.
API_BASE="https://api.example.test"
ACCESS_TOKEN="<sandbox-access-token>"
IDEMPOTENCY_KEY="create-order-client42-001"

curl --request POST \
  --url "$API_BASE/v1/orders" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Idempotency-Key: $IDEMPOTENCY_KEY" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data '{
    "currency": "VND",
    "items": [
      {"product_id": "sku_101", "quantity": 2}
    ]
  }'
~~~

**These commands are illustrative and will fail with placeholder URLs and tokens.** In real systems, inject tokens via secret stores or protected environment variables, keeping real tokens out of shell histories, Git repositories, CI logs, and screenshots. Never print `Authorization` headers into public debug logs.

### 13.2. Verifying Responses Properly

Manual inspection command:

~~~bash
# Print both headers and body to observe HTTP status, Location, and ETag.
# Never use -v with real credentials when output goes to shared logs.
curl --include \
  --url "$API_BASE/v1/orders/ord_901" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json"
~~~

Callers should verify **status** and **body**, not merely grep for **`ord_901`**. After a POST create, check **`Location`**, **`status: draft`**, and monetary units. In multi-tenant APIs, test both authorized and unauthorized accounts in the test environment.

### 13.3. Use Environment Variables for Dynamically Generated IDs

In multi-step runs, never hardcode **`ord_901`** if the server mints fresh IDs per request. Test runners should:

1. Execute POST to create the order.
2. Extract the actual **`Location`** or **`id`** from the success response.
3. Capture **`ETag`** from the response header.
4. Use that ID for subsequent GET/PATCH calls.
5. After PATCH succeeds, save the new ETag so subsequent calls do not send stale versions.
6. Clean up test resources afterward if the sandbox supports it.

This decouples workflow scripts from fixed order IDs. In human-readable prose, consistent fictional IDs remain fine as long as they are clearly labeled as illustrative placeholders across steps.

### 13.4. Never Provide "Dangerous" Commands by Default

An example that wipes data, moves real money, or disables auth for quick execution is unsafe as a quickstart. For high-impact endpoints:

- Use sandboxes and provider-supported test funds/cards.
- State required permissions and reversal procedures if any.
- Exclude live API keys, private keys, and active bearer tokens from docs.
- Never encourage disabling TLS checks, skipping webhook signature checks, or ignoring tenant boundaries.
- Never run an unbounded POST retry loop just to "test network failures."

## 14. Testing Examples So Docs Stay Aligned with Implementation

Examples valid when written easily break after schema updates. For instance, a response renamed **`total_amount`** to **`total_amount_minor_units`**, yet legacy cURL snippets still display the old name. That is **documentation drift**.

### 14.1. Multi-Layer Verification Process

| Verification layer | What it confirms |
| --- | --- |
| **Syntax** | JSON/YAML/HTTP snippets parse cleanly, except intentionally invalid negative fixtures |
| **Schema** | Valid examples conform to the matching JSON Schema / OpenAPI |
| **Semantics** | Units, enums, null/missing, statuses, errors, and permissions match the contract |
| **Runtime contract** | Live provider returns matching responses in sandbox/test |
| **Workflow integration** | Create → read → update → completion polling actually chains end-to-end |
| **Security** | No cross-tenant leaks, no real secrets, `401/403` examples leak no privileges |
| **Failure behavior** | Timeouts, retries, conflicts, and post-202 job failures match published behavior |
| **Compatibility** | Legacy/v1 clients are not broken by examples or new-version schemas |

A JSON validator alone **does not prove runtime semantics**. For example, **`status: succeeded`** in a JSON sample validates even if the underlying operation never completed. Behavioral tests against authoritative state are mandatory.

### 14.2. Fixture Table Ready for Automated Testing

| ID | Input / condition | Protocol expectation | State / side-effect expectation |
| --- | --- | --- | --- |
| **ORD-01** | Valid POST, fresh key `K1` | `201` + `Location` + `ETag` | Creates exactly one `draft` order |
| **ORD-02** | Repeated POST `K1`, same payload | Matching response per policy | Does not create a second order |
| **ORD-03** | POST `K1` with changed quantity | `409` per policy | Does not modify `K1`'s order |
| **ORD-04** | Quantity = `0` | `422` validation error | Creates no order |
| **ORD-05** | Quantity = `1` | `201` if eligible | Lowest valid quantity |
| **ORD-06** | Quantity = `999` | `201` if stock and policy allow | Highest valid quantity |
| **ORD-07** | Quantity = `1000` | `422` validation error | Creates no order |
| **ORD-08** | `shipping_note` omitted | `201` if remaining fields valid | Defaults to `null` per contract |
| **ORD-09** | `shipping_note` = `null` | `201` if contract allows | Records no note |
| **ORD-10** | `shipping_note` = `""` | `422` per illustrative policy | Creates no order |
| **ORD-11** | GET existing ID, authorized caller | `200` + `ETag` | Accurate representation |
| **ORD-12** | GET missing ID | `404` | No cross-tenant info leaked |
| **ORD-13** | PATCH with current `If-Match` | `200` + new `ETag` | Only permitted fields updated |
| **ORD-14** | PATCH with stale `If-Match` | `412` | Does not overwrite newer edits |
| **ORD-15** | POST confirm while `draft` | `202` + operation ID | Do not treat as confirmed yet |
| **ORD-16** | GET operation while `running` | `200` + status `running` | No `succeeded` artifacts yet |
| **ORD-17** | GET operation completed | `200` + `succeeded` | Confirmed postconditions verified |
| **ORD-18** | GET operation failed | `200` + `failed`/error | Does not report success |
| **ORD-19** | List page with no records | `200` + `data: []` | Empty collection is not `404` |
| **ORD-20** | Two tenants request same URI | Differs per permissions | Zero cross-tenant leakage |
| **ORD-21** | Webhook valid signature, new event | ACK per provider contract | Durable inbox store before worker processes |
| **ORD-22** | Webhook duplicate event ID | `2xx` or status per contract | No duplicate side effects |
| **ORD-23** | Webhook invalid signature | Rejected | Forged event never triggers writes |
| **ORD-24** | Gateway timeout after commit | Client may receive no response | Retry with same key creates no duplicate order |

These test cases apply to the **illustrative contract**. Another system may choose different error codes with justification, yet must maintain **one consistent rule across docs, code, and tests**.

### 14.3. Never Mix Negative Tests into Valid Examples

A conceptual fixture layout:

~~~text
examples/
  valid/
    order-create-with-note
    order-create-without-note
    order-created-response
  errors/
    order-invalid-quantity-response
    order-conflict-response
  tests/
    invalid-json-body
    quantity-zero
    stale-if-match
    wrong-tenant
    duplicate-webhook
~~~

**This layout is illustrative only**, not a requirement to create these directories for this lesson. **`valid/`** examples validate against schemas; **`tests/`** hold intentionally broken inputs asserting server **rejection**. Never allow documentation generators to display invalid payloads as recommended requests.

### 14.4. Assert Negative Side Effects Too

A test seeing `HTTP 422` and declaring "pass" might miss an implementation that wrote half an order before validation finished. For multi-record writes, also verify:

- Were any unintended orders, payments, or inventory reservations created?
- Were any events, webhooks, or emails emitted despite request failure?
- Did retries insert extra records?
- Did an `If-Match` conflict truly preserve the newer value?
- Can another tenant's request inspect the resource or metadata?
- After `202`, is the operation persisted so it resumes after worker restarts?

**Right HTTP status with wrong side effects still violates the contract.** Examples should tell testers what to inspect beyond the response body.

## 15. Information Security and Privacy in Example Data

API docs get copied across wikis, repos, tickets, sample SDKs, and public sites. Example data must therefore be safe even if readers cannot tell real from fake.

### 15.1. Exclude Sensitive Data and Real Credentials

Avoid:

- Live access tokens, refresh tokens, session cookies, API keys, or usable webhook signatures.
- Real names, phone numbers, emails, street addresses, or payment records.
- Unpublished internal URLs or request bodies containing sensitive commercial info.
- Real tenant IDs paired with error samples that expose customer details.
- Stack traces, DB connection strings, encryption keys, or infrastructure secrets.

Use consistent synthetic IDs (**ord_901**, **org_sun**, **pay_901**), test addresses, labeled placeholders, and fictional amounts. State clearly in each example **which values must be substituted** when running.

### 15.2. Avoid Placeholders That Break Schema Validation

Example:

~~~json
{
  "order_id": "<your-order-id>",
  "amount_minor_units": 500000
}
~~~

This is valid JSON since the placeholder is a string, yet **may violate ID regex patterns** under strict schema validation. Inside schema-validated examples, use **synthetic values matching the pattern**, such as **`ord_901`**. Angle-bracket placeholders like **`<access-token>`** work cleanly inside illustrative HTTP headers, clearly signaling non-runnable credentials.

For HMAC/webhook signatures, never imply **`signature-placeholder`** validates cryptographically. If providing cryptographic test vectors, supply **dedicated test keys, exact raw payload, canonicalization rules, and computed expected signatures** strictly for test environments.

### 15.3. Permission Error Examples Must Not Leak Resources

Suppose a caller in **`org_moon`** requests an order owned by **`org_sun`**. Never return an error body saying:

~~~text
Order ord_901 belonging to org_sun has total 500000 which you are not allowed to read.
~~~

That message leaks the order ID and transaction amount. Document **`403`/`404` per policy**, keeping protected resource data out of error `detail`. An error code and support `request_id` usually suffice.

### 15.4. Keep Timestamps and States Consistent Across Examples

If a **`payment.succeeded`** event occurs at **`08:02`**, an operation created at **`08:05`** should not be presented as causing that event without explanation. A workflow example must share consistent **`order_id`**, **`payment_id`**, **`event_id`**, **`currency`**, and chronologically sound timestamps—or explicitly note late/out-of-order arrivals.

Whenever you edit a single example, check whether later examples reference the updated ID or ETag. Contradictory examples mislead integrators even when every individual JSON snippet parses cleanly.

## 16. Common Anti-Patterns in API Documentation Examples

Some examples look brief and clean yet mislead readers about the contract. Audit for these errors before publishing:

| Error-prone phrasing | Problem | How to improve |
| --- | --- | --- |
| **"Returns 200 on success"** | Missing endpoint, body, and success conditions | Show full request, response, headers, before/after state |
| **"Returns 400 on errors"** | Conflates auth, validation, conflicts, and overload | Provide error taxonomy with status, code, and recovery |
| Putting **`quantity: -1`** inside `requestBody.examples` with `minimum: 1` | Valid examples contradict schema | Move to negative tests; pair with `422` response example |
| Treating **`null`** and missing fields as synonyms | Can cause PATCH to delete fields unintentionally | Document each case per media type |
| Calling **`202`** "job succeeded" | Confuses acceptance with completion | Provide operation ID, state machine, and status lookup |
| Returning **`204`** with a JSON body | Violates HTTP `204` semantics | Omit body; expose status at another endpoint if needed |
| Giving **`304`** a body like `200` | Misuses conditional responses | Use validators/metadata without representation body |
| `201` includes **`Location`** for an undocumented GET URI | Clients have no documented next step | Link create → read using consistent IDs and permissions |
| PATCH uses **`If-Match r1`** and reuses `r1` after an update | Triggers unexplained `412` | Capture new ETag and document conflict recovery |
| Order example has total 500,000 while lines sum to 600,000 | Business contradiction | Use consistent synthetic numbers and verify totals |
| Enum v1 allows `draft/confirmed` while example uses `paid` | Schema and example drift | Update enum/contract or fix example |
| Error response shows raw token or stack trace | Leaks secrets and internals | Use `request_id`, code, and safe messages |
| `401` example omits **`WWW-Authenticate`** for HTTP challenge | Incomplete auth contract | Include challenge header matching auth scheme |
| Client retries POST with new key after timeout | Risks duplicate side effects | Keep same key per intent and query status |
| Webhook ACKs before persisting event | Risks losing events on crash | Verify and persist durably before ACK per policy |
| Batch returns `200` without per-item outcomes | Clients assume all items succeeded | Return per-item results/summary or guarantee all-or-nothing |
| Stripping **`Authorization`** to shorten examples | Hides security and permissions | Keep full sample request with required scopes/permissions |
| Using **`404`** for an empty valid collection | Misleads clients into thinking endpoint is missing | Usually `200` + `data: []` if contract defines it |
| Testing only with admin tokens | Misses standard-caller and tenant-isolation bugs | Test diverse actors, roles, and tenants |

### 16.1. Especially Avoid "Fake Success Examples"

A response showing **`status: succeeded`** alongside "payment still processing" in another field creates confusion. Returning:

~~~json
{
  "operation_id": "op_201",
  "status": "succeeded",
  "payment_status": "pending"
}
~~~

is valid only if the contract defines **`operation succeeded`** as finishing a sub-task **excluding payment confirmation** (such as queuing the payment instruction). If the operation purports to "complete payment," the example is wrong. **Status names must carry precise completion criteria**, not vague developer labels.

### 16.2. Error Examples Must Not Promise More Than Can Be Proved

A gateway returning `504` after an upstream timeout cannot guarantee:

~~~text
No order was created. You can safely create a new one.
~~~

if the upstream may already have committed. The right guidance is **never infer outcome from an HTTP timeout alone**—use idempotency/operation references and reconcile. This is vital in documentation for financial partners and order-processing systems.

## 17. Editorial Workflow for Curating Examples Before Release

Rather than letting developers invent isolated JSON snippets, maintain an **example library with an inventory, owners, and direct ties to the specification**.

### 17.1. Endpoint Example Coverage Matrix

| Endpoint | Happy path | Validation/auth errors | Business conflicts | Edge cases | Workflow/retry |
| --- | --- | --- | --- | --- | --- |
| **POST /v1/orders** | `201` order created | `400/401/403/422` | Idempotency conflict | Missing/null, min/max quantity, Unicode | Timeout then retry same key |
| **GET /v1/orders/{id}** | `200` order retrieved | `401/403/404` | N/A for pure reads | Optional fields, null, ETag | Read back after POST |
| **PATCH /v1/orders/{id}** | `200` updated | `400/401/403/422` | `409/412` | Missing/null in Merge Patch | GET → PATCH → stale ETag → GET |
| **GET /v1/orders** | `200` list | `400/401/403` | Invalid cursor if applicable | `data: []`, first/last pages, limit bounds | Follow `next_cursor` to end |
| **POST /v1/order-exports** | `202` queued | `400/401/403/429` | Key conflict, job quota | Date ranges, empty file, size limits | Create → poll → download or failed |
| **GET /v1/operations/{id}** | `200` status | `401/403/404/410` | Operation belongs to another caller | `queued/running/succeeded/failed` | Bounded retry polling |
| **POST webhook receiver** | `2xx` valid ACK | Bad signature/payload | Duplicate/out-of-order event ID | Missing order, mismatched amount | Verify → persist → ACK → process |

This does not mean **every endpoint must implement every listed status**. Use the matrix to ask "which scenarios apply?", then publish **only the responses genuinely supported**. Pure read GETs need no idempotency examples, yet do need auth, ETag, and cache examples when used.

### 17.2. Editorial Metadata per Example

Internal template for managing examples:

| Field | Example |
| --- | --- |
| **Example ID** | `ORD-POST-VALID-001` |
| **Operation/contract version** | `createOrder` / API v1 |
| **Scenario** | Authorized client creates single-item order |
| **Preconditions** | Test tenant, `sku_101` in stock, fresh key |
| **Request** | HTTP POST with `Authorization`, `Idempotency-Key`, JSON body |
| **Expected HTTP response** | `201`, `Location`, `ETag`, body matching `Order` schema |
| **Expected side effects** | One `draft` order, no payment |
| **Retry behavior** | Same key + payload returns same intent |
| **Security scope** | `orders:create` in authenticated tenant |
| **Automation** | Fixture validated and executed in sandbox |

Metadata helps teams find which examples need updates when fields or workflows change. Keep internal metadata out of public docs; expose only what clients rely on.

### 17.3. Dual-Role Review Process

**Provider-side reviewer checks:**

- Do response examples match live implementation and business states?
- Are limits, permissions, failure modes, and completion criteria clear?
- Do schemas, enums, media types, statuses, and headers align with examples?
- Are recovery paths documented for timeouts and retries?
- Is there any risk of data or secret leakage?

**Caller-side reviewer checks:**

- Using docs alone, could I write a client without asking "what do I do after `202`?"
- On `422`, `409`, `412`, `429`, or `503`, is it clear whether to fix input, reload, or wait?
- Can I tell **`null`, missing, empty**, and numeric bounds apart?
- Can I run a full workflow without hardcoding IDs or leaking tokens?
- If a webhook is missed or a call times out, is there an endpoint to reconcile final outcomes?

The two perspectives catch different flaws: providers overlook things they assume "everyone knows," while callers rely on unstated assumptions.

### 17.4. Integrating Examples into the Release Pipeline

A specification pipeline can execute:

~~~mermaid
flowchart TD
    A[Contract or implementation change] --> B[Compare schemas and examples]
    B --> C[Check syntax, schema, and media type]
    C --> D[Run positive and negative contract tests]
    D --> E[Run multi-step integration tests]
    E --> F[Review security, side effects, and compatibility]
    F --> G[Publish docs versioned with release]
    G --> H[Monitor client errors and documentation drift]
~~~

Generating docs from OpenAPI without running tests against the implementation still leaves room for wrong fields or mismatched error codes. Running only happy paths against a new implementation without checking docs for legacy clients risks breaking compatibility. **An example library must evolve alongside contracts and code, not sit as a stale snapshot.**

## 18. Practice Exercise: Writing Examples for Refund Requests

Suppose Order API adds:

~~~text
POST /v1/refunds
GET  /v1/refunds/{refund_id}
GET  /v1/operations/{operation_id}
~~~

Hypothetical business requirements:

1. Callers must hold **`refunds:create`** within the payment's tenant.
2. Request body includes **`payment_id`**, **`amount_minor_units`**, **`currency`**, and `Idempotency-Key`.
3. Amount must be a positive integer not exceeding the remaining refundable balance.
4. Server accepts the request, processes asynchronously via the payment provider, and returns **`202`** with an operation ID.
5. Once the provider confirms, the refund becomes **`succeeded`**; if declined, it becomes **`failed`** per contract.
6. Provider may send duplicate or delayed webhooks; consumers must deduplicate and reconcile.
7. Clients may time out after the server persists the operation.

### 18.1. Your Tasks

Write at least:

- **One initial success example:** POST with all headers/body, returning `202`, `Location`, and operation ID.
- **One terminal success example:** GET operation or GET refund returning `succeeded` with exact amount.
- **Three error examples:** missing permission, amount exceeding refundable balance, and reused key with different payload.
- **Four edge cases:** `amount = 0`, `amount = 1`, invalid currency, and omitted `payment_id`.
- **One multi-step flow:** POST → timeout → retry same key → GET operation → webhook → `succeeded`.
- **Two side-effect assertions:** retry creates no duplicate refund; duplicate event does not double-record refund.

### 18.2. Suggested Input Sample

~~~http
POST /v1/refunds HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: refund-pay901-intent001
Content-Type: application/json

{
  "payment_id": "pay_901",
  "amount_minor_units": 100000,
  "currency": "VND"
}
~~~

Under an asynchronous model, response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_refund_901
Content-Type: application/json

{
  "operation_id": "op_refund_901",
  "kind": "refund.create",
  "status": "queued",
  "payment_id": "pay_901"
}
~~~

At this point, **never write "refund succeeded."** State only that the refund request has been accepted at the API boundary. Final outcomes come from authoritative operation/refund state.

### 18.3. Suggested Business Error Example

Suppose the payment has only **50,000 VND** remaining refundable, yet the caller requests **100,000 VND**:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/refund-limit-conflict",
  "title": "Refund exceeds remaining amount",
  "status": 409,
  "code": "REFUND_AMOUNT_EXCEEDS_REMAINING",
  "detail": "Requested amount exceeds the remaining refundable balance."
}
~~~

In this example contract, **`409`** expresses conflict with the current payment state; systems treating this as validation might choose another justified status. Distinguish **`amount = 0`** as out-of-range input (`422` per policy) from **a type-valid amount exceeding remaining balance** as a business state conflict.

### 18.4. Evaluation Criteria

A complete example suite meets these criteria:

1. **Preserves `202`'s meaning:** request accepted, business outcome not yet final.
2. **Uses the same `Idempotency-Key`** when retrying the same intent after timeout, preventing a second refund.
3. **Separates input errors from state conflicts:** `amount = 0` or missing fields vs exceeding balance.
4. **Never equates webhook `2xx` with refund completion everywhere**; receiver verifies, persists durably, and reconciles state.
5. **Prevents duplicate side effects** on repeated event IDs or worker crashes.
6. **Never leaks another tenant's permissions or funds** via statuses, error bodies, or operation lookups.
7. **Every JSON/HTTP example is syntactically valid**, except negative test cases explicitly labeled as invalid inputs.
8. **Consistent ID chain throughout:** `pay_901`, `op_refund_901`, event IDs, and refund IDs connect coherently.

## 19. Summary: Examples Must Answer Both "If It Succeeds" and "If It Fails"

A genuinely helpful API example set demonstrates:

- **Happy path:** valid request, full response, resulting state, and URIs/IDs needed for follow-up calls.
- **Error path:** structured statuses and error codes, trigger conditions, recovery steps, and forbidden side effects.
- **Edge cases:** missing, `null`, empty, `0`, min/max, new enums, timestamps/Unicode, empty arrays, pagination, and currencies.
- **Multi-step workflows:** chained requests linked by resource IDs, ETags, `Idempotency-Key`s, operation IDs, and events; separating accepted from completed.
- **Compatibility:** aligned schemas and examples, explicit API versions, and legacy clients protected from silent breakage.
- **Security:** synthetic data, token placeholders, tenant/permission enforcement, and sanitized error examples.
- **Verifiability:** examples linked to contract tests and integration tests, including timeouts, retries, and crash recovery.

**Core principle:** Good API documentation does not merely answer **"what do I send to get `200`/`201`?"**—it answers **"what actually happened, how are edge cases interpreted, what must the caller do on errors, and what evidence confirms the next step?"** Writing clear examples along these lines helps systems integrate **accurately, securely, and resiliently**, rather than only exchanging JSON under ideal conditions.
