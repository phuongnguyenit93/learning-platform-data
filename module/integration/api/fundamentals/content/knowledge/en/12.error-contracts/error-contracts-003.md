# Distinguishing Stable Error Codes from Mutable Explanatory Messages

An API returns `409 Conflict` with the message "Insufficient stock in warehouse." The sales application relies on this exact sentence to decide whether to show a "Choose another warehouse" button. A few months later, the API updates the message to "Available stock quantity does not meet the request" or responds in English: `"Insufficient available stock"`. **The transaction still fails for the exact same reason**, yet the older application suddenly fails to recognize the error.

The problem is not changing the wording. The problem is that **the client confused human-readable text with a machine-readable identifier**. A good error contract must separate:

- **HTTP status**: indicates the outcome category at the protocol layer.
- **Stable application error code**: identifies the contract-defined cause or condition so consumers can handle it automatically.
- **Explanatory message**: helps humans understand the error; it may be translated, rewritten, enriched with context, or shortened.

This lesson belongs to the **Designing Errors as Part of the Contract** chapter in the **INTEGRATION_API_FUNDAMENTALS** module. The goal is to design APIs as **communication contracts between systems**: from request–response and HTTP to error schemas, security, reliability, compatibility, and upgrade rules. The running example is a sales system calling an **inventory API** to create a stock reservation.

All URIs, error codes, and schemas in this lesson are **contract examples**, not a mandatory HTTP dictionary or standard error code names from any specific vendor.

## 1. An Error Has Two Different Audiences

When an API fails, at least three audiences read the response:

1. **HTTP clients, gateways, and monitoring systems** care about `4xx`, `5xx`, headers, retryability, and response time.
2. **Consumer application code** needs to know whether to switch warehouses, prompt for login, refresh data, wait for quota, or stop.
3. **End users and support teams** need a clear explanation, potentially in multiple languages and appropriate to their access permissions.

A single `message` field cannot reliably serve all three groups when it changes by content, language, policy, and UI.

| Component | Example | Primary Reader | Expected Stability |
| --- | --- | --- | --- |
| HTTP status | `409 Conflict` | HTTP stack, client, observability systems | Follows standard semantics; endpoint-specific mapping is part of the contract. |
| Problem type | `https://api.warehouse.example/problems/insufficient-stock` | Programs, contract documentation | **Identity and semantics** should remain stable within version/commitment scope. |
| Application error code | `INSUFFICIENT_STOCK` | Consumer handling logic | **Stable; meaning must not change** when explanation wording changes. |
| Title/message | `"Insufficient available stock"` | Operators/UI display | **Mutable** and localizable. |
| Detail | `"Warehouse WH-HCM has 1 left, requested 3."` | Error handlers, support | Varies per request and context; do not parse as a machine protocol. |
| Additional structured data | `warehouseId`, `requestedQuantity` | Consumers needing to act | Keys, types, units, and access rights must have a clear contract. |
| Request/correlation ID | `req-7b91` | Support, logs, tracing | Fresh value per request attempt; **not an error classification code**. |

**Core distinction:** "Stable" refers to the **identity and meaning of the error**, not byte-for-byte response equality. Two responses with the same error code can have different messages, request IDs, timestamps, and contextual data.

## 2. Running Example: Failed Stock Reservation

### 2.1. Request

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/problem+json
Accept-Language: vi
Idempotency-Key: checkout-order-1042

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 3}
  ]
}
```

Suppose at processing time, warehouse `WH-HCM` has only one reservable unit left. The example contract selects `409 Conflict` when a reservation cannot be created due to a conflict with current stock.

### 2.2. Error Response with a Stable Code

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi
Cache-Control: no-store
X-Request-Id: req-7b91

{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "title": "Insufficient available stock",
  "status": 409,
  "detail": "Warehouse WH-HCM currently cannot reserve 3 units of SKU-101.",
  "code": "INSUFFICIENT_STOCK",
  "instance": "/v1/requests/req-7b91",
  "warehouseId": "WH-HCM",
  "sku": "SKU-101",
  "requestedQuantity": 3
}
```

In this example:

- `409` is the **HTTP status**. The HTTP protocol itself does not automatically define `INSUFFICIENT_STOCK`.
- `type` is the **problem type identifier** following Problem Details (RFC 9457).
- `code` is an **extension field published by this API**, serving consumers that prefer not to classify by the `type` URI.
- `title` and `detail` are **explanatory text**; wording or language may change.
- `warehouseId`, `sku`, and `requestedQuantity` are **structured data** under this API's custom error schema, if permitted to be disclosed.
- `X-Request-Id` is an incident correlation ID per integration convention; it is **not an error code**, nor is it authentication proof.

An API can choose **only a stable `type`** without adding `code`. In this lesson, we deliberately design **both**: `type` is the problem type identifier, `code` is a short machine-readable alias, and the contract must ensure they **do not contradict each other**.

### 2.3. Same Cause, Different Message

An improved wording revision or an English-requesting client may receive:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "title": "Insufficient available stock",
  "status": 409,
  "detail": "The selected warehouse cannot reserve the requested quantity.",
  "code": "INSUFFICIENT_STOCK"
}
```

The consumer still identifies **the same error type** because `code` and `type` retain their meaning. To display a message, the client can use the server-provided message subject to trust and UI policy; for business handling, it relies on the error identifier and properties **with a stable schema**.

An HTTP response is not required to honor `Accept-Language`; the API must publish whether localization is supported. `Content-Language` indicates the representation language sent in the example. **Do not assume** the consumer will always receive Vietnamese just because the client sent that header.

## 3. Three Identification Layers: HTTP Status, Problem Type, and Application Code

### 3.1. HTTP Status Answers at the Protocol Layer

| HTTP Status | General Meaning | Possible Business Error Codes |
| --- | --- | --- |
| `400 Bad Request` | Request cannot be processed due to a request issue, such as invalid syntax | `INVALID_JSON`, `MALFORMED_REQUEST` |
| `401 Unauthorized` | Missing or invalid authentication credentials for the resource | `AUTHENTICATION_REQUIRED`, `TOKEN_INVALID` |
| `403 Forbidden` | Server understood the request but refuses to authorize it | `WAREHOUSE_ACCESS_DENIED` |
| `404 Not Found` | Target resource not found or server does not disclose existence | `RESERVATION_NOT_FOUND` |
| `409 Conflict` | Request conflicts with the current state of the resource | `INSUFFICIENT_STOCK`, `INVALID_STATE_TRANSITION` |
| `412 Precondition Failed` | An HTTP precondition in the request evaluated to false | `ETAG_MISMATCH` |
| `422 Unprocessable Content` | Content is syntactically valid but semantically unprocessable | `VALIDATION_FAILED` |
| `429 Too Many Requests` | Caller sent too many requests under rate-limit policy | `RATE_LIMIT_EXCEEDED` |
| `503 Service Unavailable` | Service is temporarily unable to handle the request | `DEPENDENCY_UNAVAILABLE` |

This table shows **mapping examples** only. There is no rule stating "one HTTP status corresponds to exactly one application code." `409` can express many distinct conflicts; `VALIDATION_FAILED` may be mapped to `400` or `422` depending on organizational policy and specific definitions.

**HTTP status must still be accurate.** Never return `200 OK` and hide application errors in the body:

```json
{
  "success": false,
  "code": "INSUFFICIENT_STOCK",
  "message": "Insufficient stock"
}
```

If `200` goes over the wire while creating a reservation actually failed, many clients, proxies, and observability tools will misinterpret the outcome. Only use `2xx` when the HTTP semantics of the operation and endpoint model genuinely call for it (such as a response for a composite task with its own outcome structure), never turning `200` into a wrapper for every error.

### 3.2. Problem Type Identifies the Kind of Problem

RFC 9457 describes the **Problem Details for HTTP APIs** format with media type `application/problem+json`. `type` is a URI identifying the problem category; the default when `type` is absent is `about:blank`.

Example:

```json
{
  "type": "https://api.warehouse.example/problems/invalid-transition",
  "title": "Current state does not allow this operation",
  "status": 409,
  "code": "INVALID_STATE_TRANSITION"
}
```

The `type` URI should remain a **stable identifier** and should point to explanatory documentation when feasible, covering error meaning, remediation, extension properties, and compatibility rules. On the other hand, `type` is **not an endpoint the client must fetch before every error handling step**. Clients can compare known URIs directly against the contract.

If `about:blank` is used, it represents a problem type carrying no additional semantics beyond the HTTP status; `title` should match the corresponding reason phrase. Do not reuse the same custom `type` to represent two business errors with **fundamentally different handling** and expect consumers to parse `detail` to tell them apart.

### 3.3. Application Code Is an API-Defined Machine-Readable Identifier

An API can add:

```json
{
  "code": "RESERVATION_ALREADY_CANCELLED"
}
```

This is an **extension field**, not a mandatory field defined by RFC 9457. The contract must publish whether codes are unique across the entire API or per service, casing conventions, vocabulary, version scope, how new codes are added, and mapping to `type` and HTTP status.

Example convention:

```text
Code format: UPPER_SNAKE_CASE
Scope: unique within Warehouse API v1
Identity: never reuse a code for a different cause
Meaning: describes a machine-actionable condition
Message: not part of error identity
```

`UPPER_SNAKE_CASE` is not strictly required. A system may use numeric codes, slugs, or URIs; what matters is that **identifiers do not change meaning** and **consumers know how to handle unsupported codes**.

### 3.4. Error Codes and Messages Are Not One-to-One

A single code can appear with multiple explanatory sentences:

```text
code = INSUFFICIENT_STOCK
title = "Insufficient available stock"
detail = "Warehouse WH-HCM does not have enough stock to reserve 3 units of SKU-101."

code = INSUFFICIENT_STOCK
title = "Insufficient available stock"
detail = "Requested quantity cannot be reserved at this warehouse."
```

Conversely, a generic phrase like "Unable to process request" can appear alongside **multiple codes**. Never infer `code` from `title` or use `title` as a classification key.

## 4. Rules for Designing Stable Error Codes

### 4.1. Name by Cause or Consumer Action

A useful code must be **specific enough** to help the client choose an action:

| Illustrative Code | Stable Meaning | Consumer Should Consider |
| --- | --- | --- |
| `INSUFFICIENT_STOCK` | Cannot reserve requested quantity given current inventory | Choose another quantity/warehouse or report out of stock. |
| `RESERVATION_ALREADY_CANCELLED` | Cannot perform operation because reservation is cancelled | Stop current action; fetch latest state. |
| `ETAG_MISMATCH` | HTTP conditional update with `If-Match` failed | `GET` again and resolve conflict. |
| `VALIDATION_FAILED` | Request data fails schema/validation rules | Fix fields per structured error list. |
| `RATE_LIMIT_EXCEEDED` | Caller exceeded rate limit per policy | Follow retry policy/`Retry-After` if present. |
| `DEPENDENCY_UNAVAILABLE` | An essential dependency is temporarily unable to serve | Bounded retry if operation is safe and within deadline. |
| `WAREHOUSE_ACCESS_DENIED` | Caller is not permitted to act on the warehouse | Do not auto-retry with the same credentials; fix permissions/workflow. |

Names like `ERROR_001` or `FAILED` may be stable, yet are too generic to be useful. Names overly coupled to implementation details like `MYSQL_DUPLICATE_ENTRY_1062` leak internal technology and break when switching databases.

**A code describes the error category, not each individual instance.** Do not do:

```text
INSUFFICIENT_STOCK_SKU101_WH_HCM_3
```

Instead, use:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "requestedQuantity": 3
}
```

This keeps the code stable even as SKU, warehouse, or quantity vary; parameterized data has explicit field names, types, and constraints in the schema.

### 4.2. Stability Is a Commitment to Semantics

A code should maintain the following within its published version scope:

1. **Never change the meaning** of an existing code to represent a different cause.
2. **Never silently alter the remediation action** that clients are permitted to rely upon.
3. **Never change the code simply because wording changed**, language changed, a framework changed, or an internal exception changed.
4. **Never repurpose a retired code** for a new meaning.
5. **Never turn an optional extension property into a required one** without compatibility review.

Codes are not immutable across all future versions. When business semantics genuinely change, a **new** code and migration path may be needed; while supporting the old version, keep the old code as agreed.

### 4.3. Choose the Right Granularity

If every error is lumped into `BUSINESS_ERROR`, consumers still have to parse the message to identify the cause. If a distinct code is created for every SKU or every copy edit, the code catalog becomes unmanageable.

A pragmatic rule:

> Create a separate code when consumers need **a distinct, stable handling behavior**, not merely because the message text differs.

For example, `INSUFFICIENT_STOCK` and `WAREHOUSE_ACCESS_DENIED` need separate codes because one allows choosing another warehouse while the other involves permissions. Conversely, "Only 1 unit left" and "Only 2 units left" can share `INSUFFICIENT_STOCK` with structured fields.

### 4.4. The Error Code Catalog as Part of the Contract Registry

A minimum published table should include:

| Field | Expected Content |
| --- | --- |
| `code` | Unique, stable identifier. |
| `type` | Problem type URI if using Problem Details. |
| `httpStatus` | Typically returned status, plus exceptions/mappings if any. |
| `meaning` | Business/technical condition triggering the error. |
| `recoverability` | Whether the error is fixed by new data, re-authentication, waiting/retrying, or contacting support. |
| `retryPolicy` | Whether retry is allowed, whether idempotency is needed, whether `Retry-After` applies. |
| `extensions` | Machine-readable data fields, types, units, and whether required. |
| `security` | Which data may be exposed by role/tenant. |
| `introducedIn`, `deprecatedIn` | Code lifecycle and migration path if applicable. |
| `examples` | Sample request–responses and test scenarios. |

This catalog helps SDKs, OpenAPI documentation, contract tests, support teams, and dashboards. Not every field needs to be returned in **every error response**; many attributes belong only in contract documentation.

## 5. Explanatory Messages: What Is Allowed to Change?

### 5.1. `title` Differs from `detail`

In Problem Details:

- `title` is a **short, human-readable** description of the **problem type**. For a given `type`, title meaning generally stays stable except for localization or copy improvements.
- `detail` describes the **specific occurrence**, and may include quantities, context, or safe instructions; it is not a syntax carrier for programs to parse.
- `instance` can be a URI identifying the problem occurrence, not an error type code.

Example:

```json
{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "title": "Insufficient available stock",
  "detail": "Warehouse WH-HCM can only reserve 1 of 3 units of SKU-101.",
  "instance": "/v1/requests/req-7b91",
  "code": "INSUFFICIENT_STOCK"
}
```

When wanting clients to suggest a smaller quantity, **do not force clients to extract the number `1` from `detail`**. If business rules allow, add a machine-readable field such as `currentlyReservableQuantity` with an integer type, unit, and freshness disclaimer; that value may still change by the time the client retries the reservation.

### 5.2. Localization Is the Clear Reason Not to Parse Messages

The provider might return:

| Language | `title` | `code` |
| --- | --- | --- |
| Vietnamese | "Không đủ tồn khả dụng" | `INSUFFICIENT_STOCK` |
| English | "Insufficient available stock" | `INSUFFICIENT_STOCK` |
| Revised phrasing | "Requested quantity exceeds reservable stock" | `INSUFFICIENT_STOCK` |

Consumers can use `Accept-Language` and `Content-Language` when supported by the API, but **locale must never alter the error identifier**.

If a client prefers displaying its own copy, it can map `code` to client-managed UI strings. This keeps UX and translations consistent, provided there is a **fallback** for new codes the client does not yet recognize.

### 5.3. Do Not Treat `detail` as a Machine Data Channel

Wrong:

```javascript
if (response.detail.includes("only")) {
  enableChooseSmallerQuantity();
}
```

Better:

```javascript
if (problem.code === "INSUFFICIENT_STOCK") {
  showAlternativeWarehouseOrQuantity();
}
```

If you need the quantity, use a dedicated schema-defined property:

```javascript
if (
  problem.code === "INSUFFICIENT_STOCK" &&
  Number.isInteger(problem.currentlyReservableQuantity)
) {
  showQuantitySuggestion(problem.currentlyReservableQuantity);
}
```

These JavaScript snippets illustrate handling logic and omit full HTTP error handling, validation, and authorization checks.

### 5.4. Message Safety Is Also Part of the Contract

Do not put sensitive data into `detail` just to aid debugging. Avoid:

```json
{
  "code": "AUTHENTICATION_FAILED",
  "detail": "Token eyJ... invalid; database auth-primary-03 failed at line ..."
}
```

Such messages can expose credentials, internal systems, or reconnaissance clues to attackers. Use a safe message and a correlation ID:

```json
{
  "type": "https://api.warehouse.example/problems/authentication-failed",
  "title": "Unable to authenticate request",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "detail": "Authentication credentials are invalid or expired.",
  "requestId": "req-7b91"
}
```

With `401`, follow HTTP requirements for `WWW-Authenticate` matching the authentication scheme; an error code body **does not replace** that protocol header. Do not default to distinguishing "account exists vs. does not exist" for unauthenticated callers if doing so leaks data.

## 6. Designing Error Responses with Problem Details

### 6.1. Distinguishing Standard Fields and Extension Fields

| Field | Standard RFC 9457? | Meaning |
| --- | --- | --- |
| `type` | **Yes** | URI identifying the problem type, defaulting to `about:blank` when absent. |
| `title` | **Yes** | Short natural-language summary of the problem type. |
| `status` | **Yes** | Numeric copy of the HTTP status generated by the origin for this occurrence; the status **on the wire** remains the HTTP stack source of truth. |
| `detail` | **Yes** | Explanation of the specific occurrence; not a machine-parsed protocol. |
| `instance` | **Yes** | URI identifying the occurrence; may be relative. |
| `code` | **No, extension** | Stable application error code, if published by contract. |
| `invalidParams` | **No, extension** | List of faulty fields per custom schema. |
| `requestId` | **No, extension** | Identifier linking to logs/traces per policy. |
| `retryable` | **No, extension** | Provider-defined hint; **does not guarantee safe retry by itself**. |

When using `application/problem+json`, consumers must not assume every response always includes `detail` or `code` unless the endpoint contract specifies those fields. **HTTP status and content type** form the initial classification layer; then `type`/`code` are used per agreed schema.

`status` inside JSON is useful when the error content is stored outside the HTTP envelope, but direct responses must keep it **consistent with the actual HTTP status**. Never return `HTTP/1.1 200 OK` with body `{"status": 409}` for a failed operation just because a framework defaults to 200.

### 6.2. Should Both `type` and `code` Be Required?

There are two sensible strategies:

**Strategy A — `type` is the primary identifier.** Consumers compare the `type` URI; `code` may not exist. Suitable when an organization embraces Problem Details fully.

**Strategy B — `type` plus `code`.** Consumers can compare the short code while the `type` URI serves as the documented identifier. Mapping must be consistent, especially when both appear together.

Never emit conflicting values side by side:

```json
{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "code": "TOKEN_EXPIRED"
}
```

because the two identifiers point to completely different causes. Contracts need tests to prevent fields from contradicting each other. Choosing one or two identifiers is an API design decision, **not an RFC rule requiring `code`**.

### 6.3. Validation: Machines Need Path and Rule, Humans Need Explanation

Request:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": -2}
  ]
}
```

A response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/validation-failed",
  "title": "Invalid request data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "Check the listed fields and resubmit.",
  "invalidParams": [
    {
      "pointer": "/items/0/quantity",
      "rule": "MIN_VALUE",
      "minimum": 1,
      "message": "Quantity must be greater than or equal to 1."
    }
  ]
}
```

Here `invalidParams`, `pointer`, `rule`, `minimum`, and `message` are **custom extensions**. `pointer` uses **JSON Pointer** syntax to locate the position in the example document. `rule: "MIN_VALUE"` is a stable violation identifier **if committed by the API**, while `message` can change wording or language.

Consumers can highlight the input field using `pointer` and render UI guidance from `rule`/`minimum`. There is no need to search for words like "greater than" in `message`. However, never treat any JSON Pointer as a safe path to dynamically write or mutate data without validation.

### 6.4. Do Not Leak Internal Schema in Responses

Even when `invalidParams` is machine-readable, the API should expose only paths and constraints belonging to the **request contract**, never returning stack traces, SQL queries, internal table names, or another tenant's data. If the caller lacks permission to know a resource exists, the error structure must not become a disclosure channel either.

## 7. Organizing the Error Classification Flow: Cause First, Wording Second

A service may encounter internal exceptions, dependency failures, validation issues, or state conflicts. Never copy `exception.getMessage()` directly onto the wire and expect consumers to parse it.

```mermaid
flowchart TD
    A["Request arrives at API"]
    B["Parse / authenticate / authorize"]
    C{"Can operation be processed?"}
    D["Classify error per contract<br/>HTTP status + type + code"]
    E["Safe structured data<br/>field pointer / state / retry hints"]
    F["Title / detail builder<br/>allowed locale and context"]
    G["Problem Details response<br/>Content-Type + headers"]
    H["Execute business logic and side effects"]
    I["2xx response"]
    A --> B
    B --> C
    C -->|"No"| D
    D --> E
    E --> F
    F --> G
    C -->|"Yes"| H
    H --> I
```

For the inventory error example:

```text
Domain condition: not enough reservable inventory
HTTP status:     409 Conflict (per example contract)
Problem type:    /problems/insufficient-stock
Application code: INSUFFICIENT_STOCK
Safe parameters: sku, warehouseId, requestedQuantity
Localized title: "Không đủ tồn khả dụng" / "Insufficient available stock"
Localized detail: constructed from verified safe data
```

Framework exceptions like `NullPointerException` or specific SQL errors **do not automatically become application codes**. They can be recorded in internal observability systems with data controls and mapped to an appropriate public code such as `INTERNAL_ERROR` on a `500` response to avoid exposing implementation details.

### 7.1. Multi-Layer Classification Rules

```mermaid
sequenceDiagram
    autonumber
    participant C as Sales Client
    participant G as API Gateway
    participant S as Warehouse Service
    participant D as Inventory DB
    C->>G: POST /v1/reservations
    G->>S: Request authenticated per policy
    S->>D: Check stock and reserve
    D-->>S: Insufficient available stock
    S->>S: Map domain error -> 409 + INSUFFICIENT_STOCK
    S-->>G: Problem Details + stable error code
    G-->>C: Preserve error semantics per contract
    Note over C: Use code to decide handling flow
    Note over C: Use title/detail to explain to user
```

If a gateway turns `503` into `200` or alters application codes, the consumer sees a different error than what the service intended. The contract must specify **whether the gateway is allowed to transform status, type, code, detail, or request ID**. Transformations at the edge must also be tested end-to-end.

## 8. How Consumers Handle Error Codes While Staying Compatible

### 8.1. Unknown New Codes Must Not Break Programs

An API may add new codes in the future. Older consumers need a fallback strategy: handle familiar codes, and for unknown codes, react **safely based on HTTP status/error class** and endpoint semantics.

Illustrative TypeScript example:

```typescript
type Problem = {
  type?: string;
  title?: string;
  status?: number;
  detail?: string;
  code?: string;
  requestId?: string;
};

function handleReservationError(httpStatus: number, problem: Problem) {
  switch (problem.code) {
    case "INSUFFICIENT_STOCK":
      return { action: "offer-alternative-quantity" };

    case "RESERVATION_ALREADY_CANCELLED":
      return { action: "refresh-reservation" };

    case "ETAG_MISMATCH":
      return { action: "fetch-current-representation" };

    case "VALIDATION_FAILED":
      return { action: "show-validated-form-errors" };
  }

  // Unknown code: do not guess business logic from title/detail.
  if (httpStatus === 401) return { action: "reauthenticate" };
  if (httpStatus === 403) return { action: "stop-and-show-access-error" };
  if (httpStatus >= 400 && httpStatus < 500) {
    return { action: "show-generic-client-error" };
  }
  if (httpStatus >= 500) return { action: "show-temporary-service-error" };
  return { action: "review-unexpected-response" };
}
```

This code **does not auto-retry** on `5xx`. Retrying requires checking whether the method is idempotent, whether the request might have committed, whether deadline remains, and whether the API has duplicate protection.

For unknown codes, log `httpStatus`, `type`, `code`, and request ID into sanitized telemetry. Avoid logging entire request bodies or tokens.

### 8.2. Do Not Confuse `retryable` with Safe Retry

If an API emits:

```json
{
  "code": "DEPENDENCY_UNAVAILABLE",
  "retryable": true
}
```

then `retryable` is a **provider-defined hint**, not a guarantee that an order-creation request can be resent unconditionally. For example, a `POST` that partially committed before an error response can create duplicate effects on retry if idempotency is absent.

Consumers should check:

1. Is this **the exact same request** or is the consumer creating a new operation?
2. Does the method/endpoint guarantee **idempotency** or support a reliable `Idempotency-Key`?
3. Was the previous attempt **definitely not processed**, or is the outcome unknown?
4. Should a `GET` query the transaction status first?
5. Are `Retry-After`, rate limits, backoff, and deadline respected?

Stable error codes enable **classification**; they do not replace retry and transaction design.

### 8.3. Error Codes Do Not Replace Authentication and Authorization

`AUTHENTICATION_REQUIRED` is insufficient if HTTP status, `WWW-Authenticate`, and the authentication mechanism are wrong. `WAREHOUSE_ACCESS_DENIED` also does not grant permission to probe another tenant. Never rely on a client-supplied `code` for security decisions; error codes must be produced by the provider from verified state.

## 9. Compatibility: What Can Change and What Must Be Managed?

### 9.1. Change Matrix

| Provider Change | Usually Safe for Older Consumers? | Rule |
| --- | --- | --- |
| Rewriting `detail` for clarity | **Yes** if consumers do not parse messages and semantics are unchanged | Never change `code`/`type` just for copy edits. |
| Translating `title`/`detail` into another language | **Yes** for contract-compliant clients | Convey locale per policy; clients treat messages as display text. |
| Adding an optional `requestId` field | Usually yes if consumers are tolerant readers | Do not require old clients to understand new fields. |
| Adding a new error code within a published class | **Needs verification** | Consumers must have fallbacks; providers must document meaning/code. |
| Changing `INSUFFICIENT_STOCK` to `STOCK_ERROR` for the same cause | **Breaking risk** | Clients branching on the old code will break. |
| Reusing `INSUFFICIENT_STOCK` for a permission error | **Breaking and semantically wrong** | Never repurpose error identifiers. |
| Changing HTTP status `409` to `422` | **Potentially breaking** | Clients/gateways/SDKs may branch on status. |
| Removing `code` from an endpoint committed as required | **Breaking** | Plan migration to `type` or a new version. |
| Adding a field inside `invalidParams[]` | Usually safe for tolerant readers | Do not make optional fields mandatory without a migration path. |
| Changing `requestedQuantity` type from integer to string | **Schema breaking** | Introduce a new version/schema or explicit migration. |
| Changing `type` URI while keeping `code` | **Potentially breaking** | Clients keying on `type` may fail to recognize the error. |

**Compatibility is more than valid JSON parsing.** If a client relies on an error code to trigger automatic refunds or halt shipments, changing the code's semantics can cause business harm even when fields and types stay identical.

### 9.2. Registering and Deprecating Codes

A contract evolution workflow can look like:

```text
1. Identify an error condition genuinely requiring different handling.
2. Check existing code/type catalog to avoid semantic overlap.
3. Choose a new code and stable type URI.
4. Define HTTP status, root cause, extension fields, retry policy.
5. Write default and localized messages (never used as API keys).
6. Add schema/OpenAPI definitions and contract tests.
7. Release and notify affected consumers.
8. Monitor occurrence rates and update support documentation.
9. When retiring, mark deprecated and retain history; never reuse the code.
```

You do not necessarily need to bump the major version every time a new code is added, **if the contract already permits unknown codes and consumers have safe fallbacks**. However, introducing a new error condition into a previously always-succeeding flow or changing critical codes/statuses can be significant; test with real consumers.

### 9.3. Aliases or Forwarding Old Codes: Should You?

When merging two codes into one, parallel support during a transition period can help, though you should **never** arbitrarily emit two conflicting codes in the same field. You can use versioned endpoints, advertised capabilities, or an optional `legacyCode` field if truly necessary; the goal is giving consumers a clear migration path without losing classification ability.

If the nature of an error changes (e.g., from "out of stock" to "ordering prohibited by regulation"), it is better to create a **new code** than to keep the old code and only edit the message.

## 10. Schema Modeling and OpenAPI for Error Contracts

A machine-readable schema aligns providers and consumers on which fields can be relied upon. OpenAPI 3.1 example:

```yaml
components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
          description: URI identifying the problem type, stable per contract.
        title:
          type: string
          description: Short human explanation; may be localized.
        status:
          type: integer
          minimum: 400
          maximum: 599
          description: Copy of the wire HTTP status per error contract.
        code:
          type: string
          pattern: '^[A-Z][A-Z0-9_]*$'
          description: Application error code, not UI wording.
        detail:
          type: string
          description: Occurrence explanation; not for client parsing.
        instance:
          type: string
          format: uri-reference
        requestId:
          type: string
      additionalProperties: true
```

This is a **custom schema for the example API**; not every standard Problem Details object mandates `type/title/status/code`. Marking these `required` is **an additional commitment of this API**; docs must specify which endpoints enforce it. `additionalProperties: true` allows extensions such as `invalidParams` or `requestedQuantity`, though strict type checking requires sub-schemas per problem type.

### 10.1. Specify Each Error Code, Not Just One Generic Schema

Example `409` response:

```yaml
paths:
  /v1/reservations:
    post:
      responses:
        '201':
          description: Reservation created.
        '409':
          description: Cannot create reservation due to business conflict.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
              examples:
                insufficientStock:
                  value:
                    type: https://api.warehouse.example/problems/insufficient-stock
                    title: Insufficient available stock
                    status: 409
                    code: INSUFFICIENT_STOCK
                    detail: Cannot reserve requested quantity at the selected warehouse.
                    warehouseId: WH-HCM
                    sku: SKU-101
                    requestedQuantity: 3
```

OpenAPI examples aid readability, yet **do not guarantee** `requestedQuantity` has the right type across every `type`; specialized schemas or runtime tests are needed. If an API has multiple `409` error kinds, publish the **list of codes/types** and the extensions specific to each.

### 10.2. Separating Machine Identifiers and Messages in SDKs

An SDK should model errors as:

```typescript
interface ApiError {
  httpStatus: number;       // actual status from HTTP response
  type?: string;            // problem type URI
  code?: string;            // application error code
  title?: string;           // display/reading only
  detail?: string;          // display/reading only
  requestId?: string;
}
```

If an SDK simply throws `"Error: Insufficient stock"` and discards `code`/`type`, it degrades the contract for consumers. SDKs should expose **separate properties**, preserve the HTTP status, and support fallback for unknown codes.

## 11. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Alternative |
| --- | --- | --- |
| `if (message === "Insufficient stock")` | Breaks on translation or wording edits | Compare `code` or `type`. |
| Returning `200` with `success=false` for all errors | Proxies/SDKs/metrics mistake failure for success | Use proper HTTP status codes. |
| Using HTTP status as the sole business code | Cannot distinguish conflicts sharing `409` | Add stable error type identifiers where needed. |
| Putting quantity, SKU, warehouse name into the code | Code varies per request, variant explosion | Put parameterized data into schema-typed fields. |
| Changing code alongside translation updates | Old clients mishandle the error | Keep code/type fixed, evolve messages independently. |
| Returning raw exceptions/stack traces | Leaks internals and sensitive data | Map to public error plus request ID. |
| Auto-retrying every `5xx` | Can cause duplicate transactions/load spikes | Retry based on idempotency, deadline, backoff, and policy. |
| `type` and `code` in body disagree | Consumers see contradictory classifications | Mapping catalog and contract tests. |
| Only `detail` for validation errors | Clients must parse natural language | Schema-defined `invalidParams`, `pointer`, `rule`. |
| Replacing `409` with `412` just because both are conflicts | Violates HTTP precondition semantics | `412` for failed conditional requests; `409` for state conflicts. |
| Using `requestId` as an error code | Every error gets a unique ID, impossible to group | Separate request/correlation ID from `code`. |

## 12. Security, Logging, and Observability

### 12.1. Public Error Codes, Bounded Detail

A system might encounter an internal error:

```text
SQLException at InventoryDao, deadlock, host db-inventory-02
```

Yet the public response should return only an appropriate level of detail:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-9fd2

{
  "type": "https://api.warehouse.example/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "detail": "Unable to complete the request at this time."
}
```

This is **one contextual mapping option**; an internal deadlock does not always have to become `503`. Providers must pick status codes matching the nature of the incident rather than turning system failures into `4xx` validation errors out of convenience.

Internal logs can retain the technical root cause and trace linked to `requestId` under security policies, keeping only minimal necessary data. Consumers need only give the request ID to support, never receiving hostnames, SQL statements, or credentials.

### 12.2. Avoid Using Messages to Drive Security Behavior

For example, do not distinguish "email does not exist" from "wrong password" in ways that leak identity when inappropriate under policy. Machine-readable error codes can also leak information, so enforce **permission-scoped disclosure of codes and attributes** matching security boundaries.

If a tenant A caller requests a resource belonging to tenant B, returning `RESERVATION_NOT_FOUND`/`404` or a non-disclosing error per policy may be preferable to exposing `WAREHOUSE_ACCESS_DENIED_FOR_TENANT_B`. **Stable codes do not mean every caller is authorized to see the same level of detail.**

### 12.3. Measure Error Rates by Code, Not Message

Good metric:

```text
http_requests_total{route="/v1/reservations",status="409",error_code="INSUFFICIENT_STOCK"}
```

Never put raw `detail` containing order IDs, arbitrary SKUs, or emails as **metric labels**, since cardinality explodes, costs spike, and data leaks. A bounded `code` set keeps statistics stable across message translations. Still avoid writing sensitive data into extension fields or logs without controls.

### 12.4. Contracts for User Messages and Recovery Actions

You can separate:

- **API error**: `code = INSUFFICIENT_STOCK`, sufficient for consumer identification.
- **Automated guidance**: `action = choose_alternative_warehouse` if published as a field.
- **User message**: explanation tailored to language, UX, and disclosure level.
- **Support reference**: `requestId` for internal tracing.

Avoid hardcoding "Please try again in 5 minutes" inside messages unless the system guarantees it; when hinting at retry timing, use appropriate `Retry-After` rules and treat them as **hints**, not promises of success.

## 13. Contract Tests to Prove Stability

Do not merely assert `status = 409`. Verify **code semantics**, **cross-field consistency**, **fallback under non-breaking changes**, and **business side effects**.

| ID | Scenario | Expected Verification |
| --- | --- | --- |
| ERR-01 | Insufficient stock to create reservation | HTTP `409`, `code=INSUFFICIENT_STOCK`, matching `type`, no reservation created. |
| ERR-02 | Same error with `Accept-Language: en` | `code`/`type` unchanged; title/detail may differ by language if API supports it. |
| ERR-03 | Same error, provider rewords text | Older consumers still take the right branch via code/type. |
| ERR-04 | Different SKU, warehouse, quantity | Code unchanged; dedicated parameters hold matching data when permitted. |
| ERR-05 | Malformed JSON request body | Appropriate HTTP status, contract code `INVALID_JSON`; no writes executed. |
| ERR-06 | `items[0].quantity=-2` | Code `VALIDATION_FAILED`, `invalidParams` contains accurate pointer/rule. |
| ERR-07 | Validation error with different message | UI does not parse message; handles via `pointer`/`rule`. |
| ERR-08 | Stale ETag, `If-Match` fails | HTTP `412`, code `ETAG_MISMATCH`, resource not overwritten. |
| ERR-09 | Reservation cancelled, current precondition satisfied | HTTP `409`, code `RESERVATION_ALREADY_CANCELLED` per contract. |
| ERR-10 | Missing or invalid token | HTTP `401` and scheme-appropriate `WWW-Authenticate`, no token leaked. |
| ERR-11 | Lacking warehouse permission | Status/code per policy; no cross-tenant data leaked. |
| ERR-12 | Rate limit exceeded | HTTP `429`, appropriate code; if `Retry-After` present, syntax and behavior valid. |
| ERR-13 | Dependency temporarily unavailable | HTTP `503` per mapping, stable code, no stack trace; retry not assumed safe by default. |
| ERR-14 | Error response includes `status` in body | Numeric status matches wire status per contract. |
| ERR-15 | Both `type` and `code` present | Consistent mapping, never pointing to two different causes. |
| ERR-16 | Provider adds an optional extension field | Older clients accept and safely ignore unknown field. |
| ERR-17 | Provider emits a new code | Older consumers fall back by HTTP status and avoid dangerous automatic actions. |
| ERR-18 | Copy edited while code stays same | Contract tests do not assert `detail` equals a hardcoded string. |
| ERR-19 | SDK parses Problem Details | Preserves `httpStatus`, `type`/`code`, rather than returning only an exception string. |
| ERR-20 | Traffic passes through production-like gateway | HTTP status, content type, and machine identifiers retain contract semantics. |
| ERR-21 | Logs and metrics across multiple errors with same code | Metrics carry stable code, never dynamic messages/PII as labels. |
| ERR-22 | Client timeout during reservation POST | Does not blindly retry just because code says transient; reconciles or uses idempotency per contract. |

### 13.1. Given–When–Then Acceptance Criteria

```text
AC-ERR-01: Code stays stable across language changes
Given a client sends the same reservation request exceeding current stock
When  the API is requested in Vietnamese and then in English
Then  the HTTP status is 409 in both cases
And   code is always INSUFFICIENT_STOCK
And   title/detail are allowed to differ
And   no stock reservation is created

AC-ERR-02: Structural handling instead of text parsing
Given a consumer receives a problem with code VALIDATION_FAILED
And   invalidParams contains pointer /items/0/quantity and rule MIN_VALUE
When  the provider changes the rule's message to another sentence
Then  the consumer still highlights the right field and applies contract rule handling

AC-ERR-03: Fallback for unknown codes
Given a consumer has not been upgraded to recognize STOCK_ALLOCATION_PENDING
When  the API returns HTTP 409 with that code
Then  the consumer does not crash and does not treat the request as successful
And   the consumer shows a generic error without automatically creating another order
```

New codes in these tests illustrate catalog growth. When rolling into production, include contract versions, test data, caller permissions, database/event outcomes, and end-to-end test evidence.

## 14. Practice Scenarios

### Scenario A — App Parses the Phrase "insufficient stock"

The client currently checks `detail.includes("insufficient")`. The API is preparing to support localization.

**Resolution:** Replace the string check with `code=INSUFFICIENT_STOCK` or the corresponding `type`; if quantity or warehouse is needed, add schema-typed extension fields. Improving copy should never be a breaking change.

### Scenario B — API Returns HTTP 200 with Code `VALIDATION_FAILED`

The provider argues the body already explains the issue, so returning a non-200 status is unnecessary.

**Resolution:** If the request was rejected due to validation, the response needs an appropriate HTTP status such as `400` or `422` per contract. Returning `200` misleads SDKs, proxies, and metrics; a body code does not substitute for HTTP semantics.

### Scenario C — Error Code Embeds Order ID

The server emits `ORDER_1042_ALREADY_CANCELLED`, `ORDER_1043_ALREADY_CANCELLED`.

**Resolution:** Use a fixed code such as `RESERVATION_ALREADY_CANCELLED` and put the ID in a dedicated field when permitted; avoid code explosion, metric cardinality spikes, and forcing clients to parse codes.

### Scenario D — Response Uses `409` for Stale ETag

The client sends `If-Match: "v4"` when the resource is `"v5"`; the API returns `409` with message "Data changed."

**Resolution:** For standard conditional requests where a precondition fails, `412 Precondition Failed` is usually appropriate with a code like `ETAG_MISMATCH`. `409` fits better when business state/relationships conflict even after preconditions pass. Never classify by the phrasing "data changed."

### Scenario E — API Emits a Brand-New Error

An old consumer sees `code=STOCK_ALLOCATION_PENDING` with no matching branch.

**Resolution:** Fall back safely by HTTP status and endpoint contract. Do not treat as success, do not retry infinitely, and do not infer remediation from `title`. Monitor telemetry and update the SDK if needed.

### Scenario F — Invalid Token and Overly Detailed Message

The API returns `detail` containing the raw JWT and internal auth service address.

**Resolution:** Never return secrets, internal hosts, or stack traces. Use HTTP `401`, `WWW-Authenticate`, and an appropriate auth code; keep protected internal logs keyed by request ID for tracing.

### Scenario G — Response Includes `retryable: true`

The client wants to immediately retry a payment-creating `POST` after a timeout.

**Resolution:** Never infer from that field alone that retrying is safe. Verify idempotency, transaction status, deadline, and backoff. `retryable` is a hint, not a guarantee against duplicate side effects.

### Scenario H — API Replaces `INSUFFICIENT_STOCK` with `WAREHOUSE_RESTRICTED` While Keeping the Old Message

The provider thinks the same sentence "Cannot reserve stock" makes the two codes equivalent.

**Resolution:** Two codes express two different causes: out of stock and restricted warehouse have different remediations. Never decide code changes from messages; evaluate semantics and consumer compatibility, creating or preserving distinct codes for each cause.

## 15. Checklist Before Publishing an Error Contract

1. **HTTP status:** accurately reflects the HTTP-layer outcome and never hides errors in `200`?
2. **Problem type/code:** provides stable machine identifiers for errors that consumers handle differently?
3. **Mapping:** are `type` and `code` consistent, and is HTTP status mapping documented?
4. **Messages:** are `title`/`detail` treated as mutable explanations, not logic keys?
5. **Localization:** are language rules, `Accept-Language`/`Content-Language`, and fallbacks clear?
6. **Machine data:** do validation pointers, rules, quantities, and retry hints have schemas, types, units, and limits?
7. **Security:** do responses omit secrets, stack traces, tenant info, and unauthorized data?
8. **Retry:** do codes explain recoverability without triggering dangerous retries on side-effecting requests?
9. **SDK:** can applications read `status`, `type`, `code`, and needed metadata without parsing messages?
10. **Compatibility:** do adding codes, changing status/type/code, adding extensions, or deprecating have consumer upgrade paths?
11. **Observability:** do metrics use stable codes, request IDs aid support, and controlled logs exclude unnecessary PII?
12. **Testing:** are there tests across languages, status/type/code consistency, unknown codes, gateway behavior, permissions, validation, and side effects?

## Takeaways

**Stable error codes are part of the machine-readable contract; explanatory messages are human-facing content that can change.** HTTP status indicates the outcome class, `type` or `code` lets clients classify the specific error category, and `title`/`detail` help users and support teams understand the situation. When decisions require data, provide **schema-typed structured properties** instead of forcing consumers to extract information from prose.

An API with a sound error contract lets providers **improve wording, support multiple languages, and change internals** while keeping consumer workflows intact. That is the foundation of integrations that are compatible, secure, observable, and resilient when failures happen.
