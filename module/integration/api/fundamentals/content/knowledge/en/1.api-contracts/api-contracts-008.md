# What Makes an API Easy to Understand, Easy to Use, and Easy to Change

An API is not merely a collection of URLs returning JSON. For two systems needing to integrate, an API is a **communication contract**: the provider commits to which requests are accepted, what responses mean, how errors are expressed, and what remains constant when internals change. The consumer relies on that contract to write application logic, store references, and run automated operations.

A quality API must achieve three goals simultaneously:

- **Easy to understand:** consumers recognize resources, data, states, and business rules without guessing from naming alone.
- **Easy to use:** common operations are clear, examples work, errors help fix requests, and security, pagination, and limits integrate smoothly.
- **Easy to change:** the system can add features, improve implementations, and release new versions without unintentionally breaking running clients.

These three goals reinforce one another. For instance, defining the exact meaning of `status` helps developers understand the data; a consistent error model helps them handle failure cases; committing not to change the meaning of `status` keeps integrations working after deploying a new release.

This lesson uses an **order management API** example shared by a sales app, warehouse, and shipping partners. The focus is designing a contract that can be implemented and operated long-term, independent of programming language or database technology.

## 1. What Questions Must an API Contract Answer?

Before choosing URLs or JSON formats, determine what API users need to accomplish. For order workflows, questions might include:

- How does the sales system create a new order and confirm it was created?
- Which ID does the warehouse system use to fetch the order and read its line items?
- How does a partner app distinguish an order that does not exist, lack of permission, a state conflict, or system overload?
- If an order-creation request is retried due to a network drop, will two orders be created accidentally?
- If the API adds a new field or changes its storage backend, will existing integrators have to edit their code?

A sufficiently clear contract typically covers these layers:

| Component | Questions the Contract Must Answer | Signs of Insufficient Clarity |
| --- | --- | --- |
| Scope and business logic | Whom does the API serve, and which use cases does it support? | Only a list of endpoints, lacking operation semantics |
| Resources and URIs | Which objects have identity? What is the canonical URI? | One object has multiple addresses with unclear relationships |
| HTTP | Which methods, headers, and status codes are used, and when? | Everything returns `200 OK` |
| Data schema | Which fields are required, what are their types, units, and meaning? | `amount` lacks currency or rounding rules |
| Business rules | Which states and state transitions are valid? | Clients guess from state names |
| Errors | How do clients classify and recover from errors? | Returns only free-form error text |
| Identity and authorization | Who may read/modify which objects? | Checks token validity while ignoring per-resource authorization |
| Reliability/performance | How do retries, timeouts, pagination, limits, and long-running work behave? | Duplicate orders on retry or unbounded list queries |
| Changes and operations | What are compatibility rules, versioning, notice periods, and error tracing? | Renaming fields without notifying clients |

**Contract does not mean internal implementation.** The provider can switch backend languages, split microservices, or migrate databases as long as committed client-facing behaviors stay consistent.

## 2. Understandability Starts with Consistent Models and Naming

Good names reflect business concepts. For example:

| Need | Suggested Contract | Meaning |
| --- | --- | --- |
| View one order | `GET /v1/orders/{orderId}` | A specific order resource |
| List orders | `GET /v1/orders` | A filterable/paginated collection |
| Create order | `POST /v1/orders` | Request creation of a new resource |
| Update allowed fields | `PATCH /v1/orders/{orderId}` | Controlled modification to an order |
| View line items | `GET /v1/orders/{orderId}/items` | Collection of line items within an order context |

Names like `/getOrderDetail`, `/doCreateOrder`, and `/updateOrderStatusNow` tie URIs to handler function names. Nouns and HTTP methods usually help consumers anticipate usage, yet **naming conventions only hold value when applied consistently and documented in the contract**.

### Resources Have Stable Identities

Order `ord_517` remains the same order when its status moves from `draft` to `confirmed`. Thus its URI should remain `/v1/orders/ord_517`. Avoid putting mutable values such as customer names, email addresses, statuses, or warehouse locations into canonical resource URIs.

If an order also has a display number `SO-2026-0157` and an ERP code, clarify which identifier is the **canonical ID** and which are cross-reference keys. Field names must keep stable meanings; never silently switch `id` from "sales system ID" to "ERP code" after an architecture migration.

### Vocabulary and States

The contract needs to define business terms rather than just listing values. For example:

| `status` Value | Meaning | Example Transitions |
| --- | --- | --- |
| `draft` | Order has been recorded but not yet confirmed | Can transition to `confirmed` or `cancelled` |
| `confirmed` | Order is confirmed and ready for processing | Can transition to `fulfilled` or `cancelled` under conditions |
| `fulfilled` | Order fulfillment completed per business rules | Does not automatically mean the customer has paid |
| `cancelled` | Order was cancelled per workflow | Typically a terminal state |

This is purely an **illustrative model**; each business domain must define its own meanings, who is permitted to trigger transitions, and accompanying conditions. Clients must not assume that seeing a status in JSON grants permission to set that status directly.

## 3. Exchanged Data Must Have Precise Meaning

JSON Schema is a core part of the contract. Beyond field names and types, document **units, requiredness, nullability, bounds, and interpretation**.

Example representation of an order:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-8"

{
  "id": "ord_517",
  "orderNumber": "SO-2026-0157",
  "customerId": "cus_104",
  "status": "confirmed",
  "currency": "VND",
  "totalAmountMinor": 350000,
  "createdAt": "2026-11-27T08:15:30Z",
  "items": [
    {
      "id": "itm_01",
      "sku": "SKU-RED-01",
      "quantity": 2,
      "unitPriceMinor": 175000
    }
  ],
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

In this example, describe at minimum:

- `id`: server-issued string, immutable and unique within the API; clients treat it as an **opaque identifier** without parsing internal structure.
- `orderNumber`: business-facing display number; must not be assumed to be the canonical identifier.
- `customerId`: customer reference; the server must verify the caller's access rights to both customer and order.
- `status`: one of the published values; transition rules must also be documented.
- `currency`: currency code per published standard, e.g., `VND`.
- `totalAmountMinor` and `unitPriceMinor`: integers representing the **minor currency unit** for the stated currency; for VND in this example, `350000` means 350,000 VND. Rounding, taxes, and fees must be specified precisely; avoid floating-point numbers when financial reconciliation is required.
- `createdAt`: timestamp in ISO 8601 with explicit timezone; `Z` denotes UTC.
- `items`: an array; whether element order carries meaning must be documented; do not assume defaults.
- `links.self`: canonical resource address; clients can use it to reopen the order.

### Missing Field, `null`, and Empty Value Are Three Distinct Cases

For a `deliveryNote` field:

~~~json
{} 
~~~

can mean "do not send this field" in an update request; whereas:

~~~json
{ "deliveryNote": null }
~~~

can mean "clear the note"; and:

~~~json
{ "deliveryNote": "" }
~~~

can mean "empty note." **Do not conflate all three into one meaning.** Especially for `PATCH`, specify whether JSON Merge Patch, JSON Patch, or custom update rules apply, because the semantics of `null` and arrays differ across formats.

Documentation must distinguish fields that are **required on creation**, **required in responses**, **read-only**, **updatable**, and **nullable**. A field present in a response is not necessarily permitted in create or update requests.

### Keep Structures Evolvable

Prefer full field names, stable models, and consistent types across endpoints. Do not arbitrarily call an ID `customerId` on one endpoint and `customer` on another if both hold the same identifier. Be cautious with enums: clients need to know what to do upon encountering future values unknown to older releases. If the contract permits adding values, advise clients to handle unrecognized values safely; if clients must enumerate every enum value exhaustively, adding a value can be a breaking change.

## 4. HTTP Should Be Used in Predictable Ways for Clients

HTTP provides methods, status codes, headers, and caching/conditional mechanisms. Using them as intended helps HTTP libraries, proxies, and monitoring tools behave reliably.

| Method | Common Meaning | Key Property to Remember |
| --- | --- | --- |
| `GET` | Read a resource or collection representation | Safe in request intent and idempotent; do not use to create orders |
| `HEAD` | Retrieve response metadata without a body | Useful when the API supports resource/cache checks |
| `POST` | Request processing, often creating a resource in a collection | **Not idempotent** by default |
| `PUT` | Create or replace state at the target URI per contract | Idempotent under HTTP semantics |
| `PATCH` | Apply a set of changes to a resource | Not inherently idempotent; depends on patch format |
| `DELETE` | Request removal/deletion of a resource | Idempotent in intended effect; responses across calls may differ |

"Idempotent" means executing the same request multiple times has the same **intended effect on server state** as executing it once; it does not require every response or log entry to be identical.

Common status codes:

| Status | When Appropriate |
| --- | --- |
| `200 OK` | Successful read or operation with a response body |
| `201 Created` | Resource created successfully; `Location` points to the new URI when applicable |
| `202 Accepted` | Request accepted for further processing, completion not yet asserted |
| `204 No Content` | Success with no response body |
| `400 Bad Request` | Invalid request per API rules, e.g., malformed JSON |
| `401 Unauthorized` | Missing or invalid authentication credentials |
| `403 Forbidden` | Authenticated identity lacks permission per policy |
| `404 Not Found` | Resource not found, or existence hidden per security policy |
| `409 Conflict` | State conflict or business constraint violation |
| `412 Precondition Failed` | Conditions such as `If-Match` were not satisfied |
| `422 Unprocessable Content` | Syntactically valid content that cannot be processed per published rules |
| `429 Too Many Requests` | Rate limit exceeded |
| `500 Internal Server Error` / `503 Service Unavailable` | System error or service temporarily unable to serve |

Choose a consistent classification. Some APIs use `400` for all validation errors while others separate `422` for semantic errors; consumers need a clear rule rather than insisting every system pick one single code.

## 5. A Sample Integration Flow from Creation to Read and Update

Suppose the sales app creates an order and passes its ID to the warehouse system. The sample contract below illustrates the elements to publish.

### Step 1: Creating an Order with Duplicate Protection

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-pos-20261127-000157

{
  "customerId": "cus_104",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517

{
  "id": "ord_517",
  "status": "draft",
  "customerId": "cus_104",
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

The server calculates prices and assigns IDs; clients do not supply `id` or `totalAmountMinor` unless allowed by the contract. The `Idempotency-Key` header is an **application convention in this example**, not an automatic guarantee of `POST`. The contract must specify:

- Key uniqueness scope (per client, account, or endpoint), result retention duration, and length limits.
- Resending the **same key with the same valid content** returns the corresponding outcome rather than creating a second order.
- Reusing the same key for **different content** returns a documented conflict error.
- If the client does not know whether the first attempt succeeded, how to look up the outcome by key or external reference.
- If idempotency keys are not supported, what reconciliation or deduplication strategy the client must use instead.

### Step 2: Fetching a Resource by Its Issued Identity

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-8"

{
  "id": "ord_517",
  "customerId": "cus_104",
  "status": "confirmed",
  "currency": "VND",
  "totalAmountMinor": 350000,
  "items": [
    { "id": "itm_01", "sku": "SKU-RED-01", "quantity": 2, "unitPriceMinor": 175000 }
  ]
}
~~~

This example shows the current representation may differ from the creation response: the order was confirmed afterward. Yet `ord_517` remains the exact same order. The warehouse system stores the **stable ID** and retrieves updated state without needing to understand internal storage.

### Step 3: Avoiding Overwriting Changes from Another System

When multiple clients update the same order, use conditional updates if supported by the API:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote": "Deliver during business hours"
}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-9"

{
  "id": "ord_517",
  "status": "confirmed",
  "deliveryNote": "Deliver during business hours"
}
~~~

If another party modified the order and its version is no longer `"order-8"`, the server can return `412 Precondition Failed` so the client rereads and resolves the conflict. `If-Match` verifies the **representation version**, without replacing business rules on who may edit `deliveryNote` or change status.

### Step 4: Filtered Listing with Pagination

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    { "id": "ord_517", "status": "confirmed" },
    { "id": "ord_518", "status": "confirmed" }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-cursor-value"
  }
}
~~~

The contract must state the maximum `limit`, how to pass `cursor` on the next call, the stable sort order, and what happens if the list changes during traversal. Cursor tokens are opaque server-issued data; callers should not edit or infer internals from them.

## 6. Good Errors Are Part of API Usability

Clients need to decide what to do on error: fix inputs, prompt user re-login, stop retrying, wait before retrying, or alert operations. Therefore, errors must have a **stable structure** beyond HTTP status codes.

A sample using `application/problem+json`:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req_92c

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Only orders in draft status can be confirmed.",
  "instance": "/v1/orders/ord_517",
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req_92c"
}
~~~

In this sample, `type` identifies the **error category** (link is illustrative only), `title` is a summary, `detail` explains to operators, `code` is an extension field for programmatic application handling, and `requestId` aids log lookup. The contract must list supported error codes and their meanings. Clients should handle errors by **status code and stable error code**, not by exact string matching on `detail`, since messages may change or be localized.

Avoid two patterns that cause trouble:

- Returning `200 OK` with `{"success": false}` for every error prevents HTTP libraries and monitoring tools from distinguishing success from failure.
- Returning stack traces, SQL statements, or sensitive data to clients. Provide safe messages with a `requestId`; keep internal details in protected logs only.

For field-level errors, you can publish a `violations` list with field names and violation codes, e.g., `{"field":"items[0].quantity","code":"MUST_BE_POSITIVE"}`. Standardize how field paths are denoted and ensure no unauthorized information leaks.

## 7. Usability Also Means Predictability During Network and System Failures

In integration environments, connections can drop after the server processes a request yet before the client receives the response. That is why API design must spell out **retries** and **outcome reconciliation**.

Clients should distinguish:

| Scenario | Generally Appropriate Handling |
| --- | --- |
| `400` or invalid input error | Fix the request; do not auto-retry as-is |
| `401` | Refresh credentials when allowed by the flow |
| `403` | Check permissions; do not retry infinitely |
| `409` or `412` | Reread current state or version, then apply conflict resolution rules |
| `429` | Throttle rate; honor `Retry-After` if provided |
| `503` or timeout | Bounded retries with exponential backoff and jitter; verify safety of resending |
| Timeout after `POST` create | Look up outcome or resend with a committed deduplication mechanism |

The API must publish rate limits, relevant timeouts, maximum request sizes, token lifetimes, and when written data becomes visible. For long-running work—such as exporting millions of orders—holding an HTTP connection open for minutes is fragile. A job resource can be used instead:

~~~http
POST /v1/export-jobs HTTP/1.1
Content-Type: application/json

{ "reportType": "orders", "fromDate": "2026-11-01", "toDate": "2026-11-26" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_73
Content-Type: application/json

{ "id": "job_73", "status": "pending" }
~~~

The client polls `GET /v1/export-jobs/job_73` to observe `pending`, `running`, `completed`, or `failed`; upon completion, it accesses results per granted permissions. **`202 Accepted` only asserts the processing request was accepted**, not that the job has finished. If the API sends webhooks for notifications, publish signature verification, event replay, ordering, and duplicate delivery expectations.

### Data Consistency

Not every system observes writes instantaneously. If the warehouse reads an order from a replica right after the sales system confirms it, lag may exist. The API should clarify the consistency model consumers may expect—for instance, whether read-after-write sees fresh data immediately, which version marker indicates updates, and whether sync events must be awaited. Ambiguity here causes integration bugs even when URIs and JSON are valid.

## 8. Security Must Be Built into the Contract Design

APIs often sit across system and organizational boundaries. The contract must state both **authentication** and **authorization**:

- **Authentication:** identify which user or application is calling; e.g., bearer access tokens over HTTPS. Never put real tokens in documentation examples or logs.
- **Authorization:** verify the caller is allowed to perform the operation on **that specific resource**. Holding a valid token does not grant access to every order.
- **Data scoping:** in multi-tenant APIs, every list query and ID lookup must be checked against tenant/organization and caller permissions.
- **Least privilege:** grant only needed scopes—for example, separating read-order permission from edit or cancel permission; enforce server-side.
- **Information protection:** avoid placing personal data, tokens, or secrets in paths/queries that appear in logs; minimize sensitive fields in JSON.
- **Input bounds:** validate schemas, string lengths, array sizes, ownership of referenced objects, and payload sizes to prevent abuse.

For example, if a carrier system knows `orderId` yet is unauthorized to read customer payment details, the response must include only the shipping details needed. Field-level permissions or purpose-built representations should be designed alongside the data model rather than bolted on after clients already rely on over-exposed JSON.

## 9. Performance Is Designed into the API from the Start

An "easy to use" API cannot force clients to make hundreds of calls to render one screen or download an entire dataset just to fetch 20 orders. Performance decisions belong in the contract:

| Need | Rule to Publish | Benefit |
| --- | --- | --- |
| Large lists | `limit`/`cursor` pagination, max page size | Controls load and memory |
| Search | Supported filters, value limits, default sort | Avoids ambiguous or very expensive queries |
| Payload reduction | Return needed fields or support field selection where genuinely needed | Saves bandwidth and processing time |
| Multi-relation queries | Suitable composite responses or bounded expansion | Prevents N+1 request patterns |
| Infrequently changing data | `ETag`, `If-None-Match`, sensible cache policies | Reduces redundant transfers |
| System overload | `429`, `503`, `Retry-After`, and concurrency limits if any | Protects service and helps clients self-throttle |

For example, a client can send:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
If-None-Match: "order-8"
Authorization: Bearer <access-token>
~~~

If the representation remains valid under cache and access rules, the server can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-8"
~~~

`304` carries no response body; the client reuses its cached representation per cache rules. Be careful caching user data: never allow shared caches on private resources by default, and configure cache headers accordingly.

Performance is also **measurability**. Providers should establish latency targets, error rates, and load limits around critical paths; track errors by endpoint and error code, and propagate `requestId` for tracing. Do not commit to latency or throughput numbers unless the system has been verified against them.

## 10. Easy to Change Means Keeping Compatibility Commitments

APIs always evolve: new payment methods, list filters, order attributes, or processing rules. The question is not whether changes occur, but whether **older clients keep working per prior promises**.

A change is considered compatible when clients complying with the old contract still process responses validly and retain business meaning. This depends on everything the contract published, not only whether JSON still parses.

| Proposed Change | Common Assessment | Rationale/Handling |
| --- | --- | --- |
| Add optional response field | Usually compatible if clients are instructed to ignore unknown fields | Does not force old clients to understand new data |
| Add optional query filter | Usually compatible | Old behavior when filter is omitted stays intact |
| Add required field to order creation request | Usually breaking | Old clients cannot send a field they do not know about |
| Change `totalAmountMinor` from integer to string | Risks breaking | Breaks client data types and arithmetic |
| Change meaning of `confirmed` to "paid" | Semantically breaking | Old clients execute wrong workflow steps |
| Change error status from `409` to `200` on conflicts | Potentially breaking | Alters error-handling logic and monitoring |
| Add enum value `on_hold` | Depends on contract | Can break clients treating enums as closed sets |
| Change URI or canonical ID | Usually breaking | Invalidates links, bookmarks, and cross-references |
| Add a new endpoint | Usually compatible | Old clients are not forced to call it |

### Versioning and Change Lifecycle

Using `/v1` in URIs is a visible versioning strategy, alongside alternatives like media types or headers. Whichever approach is chosen, answer:

1. What qualifies as a change requiring a new version?
2. How long is a version supported, and how much advance notice do clients receive?
3. Can two versions run in parallel during migration?
4. When retiring a version, where is the migration guide for IDs, endpoints, schemas, and errors?
5. Are old clients tested automatically against new contracts before release?

Avoid releasing a new version for every optional field; equally, do not change committed behavior under the same version just because internal architecture changed. Mark fields/endpoints **deprecated** first, announce end-of-support dates and replacements, and keep old-version documentation available during transition.

Especially in multi-organization integrations, never assume every client will upgrade on the same day. Compatibility must be managed as a time-bound operational commitment.

## 11. Documentation and Tooling Turn a Contract into Something Usable

A contract existing only in the designer's head will quickly be interpreted differently. Good documentation gives an engineer who did not build the API enough context to integrate independently:

- Purpose, consumers, system scope, and business glossary.
- Authentication mechanism, required scopes/permissions, and sandbox environments.
- Endpoints, methods, headers, query parameters, request/response schemas, plus success and error examples.
- Requiredness, defaults, nullability, units, timestamps, and state rules.
- Limits, pagination, idempotency, concurrency, retries, and timeouts.
- Compatibility policies, change notices, versioning, and operational support.

**OpenAPI** is a structured way to describe HTTP contracts for generating docs and assisting validation; however, a syntactically valid OpenAPI file does not guarantee **business rules** are clear. For example, a schema can define `status` as a string with several valid values, yet clients still need to know which transitions are permitted and who has authority to make them.

A minimal OpenAPI snippet for reading an order:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      summary: Get an order by ID
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
          description: Stable system-issued order ID
      responses:
        '200':
          description: Order read successfully
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [draft, confirmed, fulfilled, cancelled]
        '404':
          description: Order not found or hidden by access policy
~~~

This is merely an **excerpt describing one operation**, not a full API specification: remaining fields, security schemes, error responses, and examples must be added. Maintain docs and OpenAPI versions alongside implementation code, and verify that published contracts do not drift from actual responses.

### Testing Contracts from the Client Perspective

Do not merely test that the server "returns 200"; build scenarios proving client promises:

1. Send a valid order creation request, capture `Location`, and `GET` by that exact ID.
2. Send a request missing a required field; receive structured HTTP and error codes that are actionable.
3. Resend a creation request with the same idempotency key; confirm no unintended second resource is created.
4. Update with a stale ETag version; receive the appropriate precondition error without overwriting newer data.
5. Access another tenant's order; confirm no data or sensitive details leak.
6. Paginate through multiple pages; verify filters stay intact and clients need not parse cursor internals.
7. Run clients built against the prior contract against the new server build; detect compatibility breaks.

These checks can be automated as contract tests, integration tests, or deployment pipeline gates. Consumers should also test resilience to newly added response fields and transient errors.

## 12. Warning Signs That an API Is Hard to Use

| Symptom | Consequence for Integrators | Contract Remedy |
| --- | --- | --- |
| Same object has multiple names and URIs | Unclear which reference to store | Pick canonical ID/URI; document aliases if any |
| Vague field names like `data1`, `value`, `time` | Easy to misinterpret business meaning | Name meaningfully; document units and timezones |
| Every error is `500` or `200` | Cannot tell client bugs from server failures | Standardize statuses and error codes |
| Duplicate orders on retry | Data mismatches, financial cost | Define idempotency or reconciliation lookups |
| List endpoints return unbounded results | Slow queries, timeouts | Add pagination, filtering, and payload caps |
| Clients break whenever a JSON field is added | System becomes brittle to evolve | Document unknown-field rules and compatible changes |
| No guidance on per-resource authorization | Data leaks or puzzling `403` errors | Document scopes, tenancy, and access conditions |
| No complete request/response examples | Every partner guesses differently | Publish runnable examples and typical errors |

### Pre-Publish Endpoint Checklist

- [ ] Consumers clearly understand the purpose, resource identities, and related business rules.
- [ ] URIs, HTTP methods, headers, and status codes follow shared conventions.
- [ ] Schemas specify required fields, read-only fields, `null`, data types, units, and timestamps.
- [ ] At least one success example and key failure scenarios have been verified.
- [ ] Authentication, per-resource authorization, and protection of sensitive data are in place.
- [ ] Creations and updates define strategies for duplicates, conflicts, and timeouts.
- [ ] Large lists enforce pagination/limits; common queries have suitable performance design.
- [ ] Versioning, unknown fields, new enum values, and change notices have defined rules.
- [ ] Documentation, specifications, and runtime behavior are verified in sync.
- [ ] Incident tracing via `requestId` and support channels exist for integrators.

## 13. Apply It Yourself: Evaluating a New API

Suppose a partner proposes an inventory dispatch API:

~~~http
POST /api/doExport HTTP/1.1
Content-Type: application/json

{ "order": "SO-157", "value": 1200 }
~~~

and always returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{ "success": false, "message": "Error" }
~~~

Try answering:

1. Is `order` a canonical ID or a display order number? Is it unique across systems?
2. What unit does `value` carry, and is it a quantity, monetary value, or weight?
3. How can the client tell apart a bad request, expired permissions, insufficient stock, state conflict, and transient outage?
4. If the server dispatched stock yet the network dropped before the response arrived, will resending create a duplicate dispatch note?
5. If dispatch takes several minutes, when does the client know it actually finished?
6. How can a `warehouseId` property be added so old clients keep working?

**Improvement direction:** design resources `/v1/warehouse-exports` or `/v1/shipments` using proper business terms; separate canonical order IDs from reference numbers; give fields clear names and units; use structured status codes/error codes; publish idempotency and processing status mechanisms; define versioning and schema extensibility. Then validate with an end-to-end integration scenario and realistic failure cases.

## Key Takeaways

An easy-to-understand API has **well-defined resources, data, and states**. An easy-to-use API has **consistent HTTP behavior, helpful errors, working examples, and sound security, reliability, and performance mechanisms**. An easy-to-change API has **stable identities, compatibility rules, up-to-date docs, and pre-release contract checks**. Together, these qualities enable an API to remain a trustworthy communication contract between independently evolving systems.
