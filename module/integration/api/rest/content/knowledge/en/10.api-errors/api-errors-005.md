# Stable Business Error Codes and Extension Fields

## 1. Why Does an API Need Stable Business Error Codes?

When a REST API rejects order creation due to insufficient inventory, a `409 Conflict` response tells the client the request **conflicts with the resource's current state**. However, `409` alone is not enough for the client to know whether to prompt the user to lower the quantity, pick another product, or reload the order. An application code like `INSUFFICIENT_STOCK` supplies that meaning.

Similarly, different causes can all lead to `422 Unprocessable Content`: an invalid shipping address, a negative quantity, or a malformed promo code. Clients may need to handle each differently while the HTTP status maintains its general semantics.

A solid error design uses **two complementary layers**:

- **HTTP status:** reflects request handling outcomes per protocol standards, enabling browsers, HTTP clients, gateways, caches, monitoring, and retry mechanisms to interpret the situation accurately.
- **Stable business error code:** a contracted identifier for each **consumer-meaningful problem type**, allowing clients to display messages, guide users, or branch logic without reading `detail` prose.

There are often also **extension fields** to supply structured info: invalid fields, valid business states to transition to, quantity limits, or correlation IDs. These fields must be defined and controlled, never a dumping ground for entire exceptions, domain objects, or database details.

This lesson belongs to the **API Errors** chapter in the **INTEGRATION_API_REST** module. Its content connects resource/URI, HTTP method, and status design directly with data contracts, idempotency, authentication, authorization, OpenAPI, error handling, and testing on Java/Spring or equivalent platforms.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **HTTP status**, **business error code**, **Problem Details type URI**, **display message**, and **extension fields**.
2. Establish naming, documentation, and lifecycle rules for error codes so clients can safely depend on them.
3. Design error responses per **RFC 9457 Problem Details** with appropriate extensions and zero data leakage.
4. Identify backward-compatible changes versus breaking changes when adding, modifying, or removing error codes/extension fields.
5. Implement error mapping with Spring MVC `ProblemDetail`, OpenAPI descriptions, and contract tests.
6. Combine error codes with HTTP statuses, retry policies, localization, observability, and security.

## 2. A Running Example: Creating an Order with Insufficient Stock

Suppose the client sends:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json
Idempotency-Key: checkout-123

{
  "customerId": "c-42",
  "items": [{"sku": "SKU-01", "quantity": 8}]
}
```

Actual inventory only has 3 items left. If the contract treats this as a conflict with current inventory state, the response can be:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "Not enough product quantity available to create the order.",
  "instance": "/problems/occurrences/req-7d92",
  "code": "INSUFFICIENT_STOCK",
  "traceId": "req-7d92",
  "items": [
    {
      "sku": "SKU-01",
      "requestedQuantity": 8,
      "availableQuantity": 3
    }
  ]
}
```

In this example:

| Component | Role |
|---|---|
| `409` in the HTTP response | Reflects a current-state conflict preventing the order creation operation from completing |
| `type` | Stable URI identifying the **problem type**, optionally linking to explanatory docs |
| `title` | Short title for the problem type, convenient for humans |
| `status` in body | Matching HTTP code repeated inside Problem Details, informational |
| `detail` | Description for the specific error occurrence; wording or language may change |
| `instance` | URI identifying the problem occurrence; here a traceable identifier |
| `code` | **Application-defined extension**, stable for clients to branch on per contract |
| `traceId` | Extension aiding telemetry correlation; reveals no infrastructure details |
| `items` | Extension supplying structured data for clients to display or suggest fixes |

**Important security point:** `availableQuantity` should only be returned when the user is authorized to know exact inventory counts. For public APIs, you might return only `maxAllowedQuantity` if policy permits, or omit actual stock counts altogether.

The response could use `422` if the API's business rules define a request with that quantity as unprocessable content. Do not pick arbitrarily between `409` and `422` per request: you need **a justified rule, published in OpenAPI and applied consistently**.

### Anti-pattern: status 200 containing an error

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "message": "Insufficient stock",
  "errorCode": "INSUFFICIENT_STOCK"
}
```

The client still sees the code, yet the HTTP layer declares success. Retries, `5xx` metrics, logging, caches, and code generators may misinterpret the result. Business codes **complement HTTP statuses**, never excuse turning every outcome into `200`.

## 3. Distinguishing Identifiers and Messages in Errors

| Concept | Intended for whom? | Expected stability | How should clients use it? |
|---|---|---|---|
| **HTTP status** (`409`) | HTTP infrastructure and clients | Stable per API semantics | Handle error categories, auth, cache, retry, preconditions |
| **`type` URI** | Integration clients and API docs | Should remain stable in identity/semantics | Identify problem type, look up docs; usable as branching key |
| **`code` extension** (`INSUFFICIENT_STOCK`) | Application clients and SDKs | **Stable per published contract** | Drive UI/business flows in a controlled way |
| **`title`** | Humans | May be edited or localized | Display when suitable, do not parse |
| **`detail`** | Humans, operations support | May vary by context/language | Display safely, do not string-compare |
| **`instance`** | Support/observability | May differ per error occurrence | Trace a single occurrence |
| **`traceId`** | Technical support/telemetry | Varies per request or trace | Send to support, correlate logs |
| **`errors`**, `items` | Specific clients | Structure should be versioned once contracted | Read typed fields and handle missing fields |

There are two common ways to identify problem types:

1. **Use the `type` URI as the authoritative machine identifier** and have clients compare that URI. This aligns with the spirit of Problem Details.
2. **Add a short, stable `code`** so apps and SDKs are ergonomic, while `type` remains the URI identifying the problem type/documentation.

If choosing the second option, you must **define a stable relationship between `type` and `code`**; never create two fields with conflicting meanings. Notably, `code` is an **API-specific extension**, not a mandatory standard member of RFC 9457.

### Why not use message as the error code?

A client like this breaks easily:

```javascript
if (response.detail === "Insufficient stock") {
  showQuantitySelector();
}
```

As soon as the content team changes it to “Requested quantity exceeds available stock”, adjusts punctuation, or adds Vietnamese/English support, the branch stops running. Clients should inspect `code === "INSUFFICIENT_STOCK"` and use `detail` solely for display.

## 4. Problem Details per RFC 9457 as an Extensible Foundation

RFC 9457 defines how to represent structured error info for HTTP APIs. The common JSON media type is `application/problem+json`. A Problem Details object has standard members:

- **`type`**: URI referencing the problem type. If absent, defaults equivalently to `about:blank`.
- **`title`**: short description of the problem type, expected to stay stable except for localization.
- **`status`**: HTTP status code used by the Problem Details generator for this case; advisory/informational inside the body.
- **`detail`**: explanation of the problem in this specific occurrence, not guaranteed to stay stable.
- **`instance`**: URI identifying a specific occurrence of the problem.

Not all of these fields are **required to appear** by the RFC. An application may impose **stricter rules** (such as always including `type`, `title`, `status`, `code`) if clearly published. When the response is still HTTP, **the actual HTTP code is the protocol-level status**; the body cannot override it.

Example of a simple authentication problem:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Valid authentication credentials are required."
}
```

Here `about:blank` fits because the problem type needs no specialized description beyond `401`. When clients need to handle a specific business failure, the application can provide a dedicated `type` URI and `code` extension.

### Extension rules

RFC 9457 permits adding **extension members** outside the standard fields. Extension names and structures are part of the **API-defined contract**; never assume generic HTTP clients understand them automatically. A useful extension member should answer:

1. Which legitimate client action does it serve?
2. What is its data type? Can it be absent or `null`?
3. When is it returned? When must it be hidden for privacy?
4. To what extent can the client trust and display the value?
5. When its structure/meaning changes, what is the compatibility impact?

## 5. Designing a Business Error Code Catalog

Instead of letting each controller invent codes, maintain an **error catalog** with clear ownership. The catalog can be managed alongside the OpenAPI contract and tests.

### Naming conventions

Choose a readable convention, such as uppercase letters with underscores:

```text
INVALID_REQUEST
VALIDATION_FAILED
ORDER_NOT_FOUND
ORDER_STATE_CONFLICT
INSUFFICIENT_STOCK
PAYMENT_ALREADY_PROCESSED
PAYMENT_DECLINED
DISCOUNT_CODE_EXPIRED
RATE_LIMITED
DEPENDENCY_UNAVAILABLE
INTERNAL_ERROR
```

These are merely **examples**, not a universal code set for every API. When picking a namespace:

- Use **stable, concise codes describing a consumer-actionable cause**, like `ORDER_STATE_CONFLICT`.
- Separate by domain when multiple teams own areas—for instance `ORDER_`, `PAYMENT_`, `ACCOUNT_` prefixes—to avoid colliding meanings across services.
- Never embed exception class names, table names, database names, stack traces, or internal URLs into public codes.
- Never embed dates, releases, localized messages, or user IDs into `code`.
- Avoid minting a new code for every field value. `VALIDATION_FAILED` can use an `errors` list to pinpoint field paths and violated rules.
- Never use `UNKNOWN_ERROR` for known situations where clients have specific handling.

An overly broad code like `BAD_REQUEST` adds little beyond HTTP 400; an overly specific code like `ORDER_123_SKU_09_LEFT_3` has unbounded cardinality. Error codes should identify the **problem kind**, with per-occurrence data placed in controlled extensions.

### Example maintainable catalog

| `code` | Expected HTTP status | `type` | Meaning | Suggested client action |
|---|---:|---|---|---|
| `VALIDATION_FAILED` | 422 or 400, pick one convention | `/problems/validation-failed` | Content fails defined validation rules | Show per-field errors |
| `ORDER_NOT_FOUND` | 404 | `/problems/order-not-found` | No accessible order found | Show missing/unavailable state |
| `INSUFFICIENT_STOCK` | 409 | `/problems/insufficient-stock` | Current inventory cannot meet quantity | Let user adjust quantity or product |
| `ORDER_STATE_CONFLICT` | 409 | `/problems/order-state-conflict` | Invalid state transition | Reload state, do not blindly retry |
| `DISCOUNT_CODE_EXPIRED` | 422 | `/problems/discount-code-expired` | Promo code no longer valid per contract | Remove/enter another code |
| `RATE_LIMITED` | 429 | `/problems/rate-limited` | Request quota exceeded | Honor `Retry-After` and back off |
| `DEPENDENCY_UNAVAILABLE` | 503 | `/problems/dependency-unavailable` | System temporarily unavailable due to dependency | Bounded retry when safe |
| `INTERNAL_ERROR` | 500 | `/problems/internal-error` | Unexpected server error | Generic notice, provide trace ID |

The `type` values in the table are shown as paths for brevity; JSON responses should use full published URIs like `https://api.example.test/problems/insufficient-stock`. Once an API chooses a fixed mapping for `VALIDATION_FAILED`, avoid writing “422 or 400” in the production catalog: **lock in one status for each defined scenario**.

### Can one error code map to multiple HTTP statuses?

Designs exist where one problem type leads to different statuses depending on method/context, but this makes clients harder to reason about and docs harder to verify. For **business errors with stable semantics**, prefer consistent mapping; when a genuine distinction is needed, consider **two separate problem types**.

For example, `ORDER_NOT_FOUND` fits `404`. Never use `ORDER_NOT_FOUND` with `200` on one endpoint and `500` on another simply because two backend teams follow different conventions. When reading a job status resource containing `"status":"FAILED"`, `GET` can still return **200** because the read operation succeeded; that is the **resource's domain state**, not Problem Details.

## 6. Separating Error Code, Cause, and Remediation Guidance

A stable code should answer “what kind of error happened?”, without packing every remediation instruction into the code name. You can separate:

- **`code`**: problem identity, e.g. `INSUFFICIENT_STOCK`.
- **`detail`**: human-friendly description, localizable.
- **`errors`/`items`**: concrete data helping the client handle it.
- **`Retry-After`**: HTTP header if applicable for retryable-later situations.
- **`retryable`** *(optional)*: application hint on policy retryability; does not guarantee a retry is safe.
- **`type` documentation**: causes, triggering conditions, remediation steps, and examples.

Avoid encoding mutable hints into codes:

```text
WRONG: INVENTORY_LOW_RETRY_IN_3_SECONDS
RIGHT: INSUFFICIENT_STOCK
       + appropriate detail
       + controlled extensions if needed
```

Never let clients **automatically retry a payment creation command** solely because the body contains `"retryable": true`. Always consider the HTTP method, idempotency key, processed transaction state, deadline, and `Retry-After`.

## 7. Which Extension Fields Are Worth Putting in Responses?

| Extension | Suggested type | Purpose | Notes |
|---|---|---|---|
| `code` | string | Identifies error type for clients | Immutable once published, no IDs embedded |
| `traceId` | string | Contact support, correlate traces/logs | Never a secret/token |
| `errors` | array of objects | Errors for payload fields/paths | Cap item count; filter sensitive values |
| `resourceId` | string | Names the resource needing follow-up | Only when client is authorized to know the ID |
| `currentState` | string | Shows valid state client is allowed to see | Do not expose internal workflows |
| `allowedTransitions` | array of strings | Lets UI suggest available actions | Does not replace server-side authorization |
| `maxAllowedQuantity` | integer | Helps adjust to a valid quantity | Only if policy allows disclosing |
| `limits` | object | Describes quotas relevant to the request | Distinguish quotas from sensitive data |
| `retryable` | boolean | Hint that retrying may be considered | Must align with idempotency and HTTP status |
| `documentationUrl` | string URI | Links to remediation guide | Unnecessary when `type` already serves as docs |

An API does not need to return all of these extensions. Every added field increases **payload size, security surface, and compatibility burden**. Add them only when there is a clear consumer and action.

### Distinguishing required and optional fields

An application schema pattern might pick:

- Required: `type`, `title`, `status`, `code`.
- Optional: `detail`, `instance`, `traceId`, `errors`, `limits`.
- Per `code`: require certain extensions with consistent types/conditions, e.g., `VALIDATION_FAILED` may always return `errors` as an array, even empty in some cases.

These are **application rules**, not mandatory RFC 9457 requirements. Clients should have fallbacks when optional extensions are absent and must **ignore unknown members** to remain forward-compatible.

## 8. Designing a Consistent Validation Error List

An invalid order creation request can fail in multiple places. Returning only `"detail":"Invalid data"` forces clients to resubmit repeatedly to uncover each problem.

Sample response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "detail": "Please review the indicated fields.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "MIN_VALUE",
      "message": "Quantity must be greater than 0.",
      "parameters": {"minimum": 1}
    },
    {
      "path": "/shippingAddress/postalCode",
      "code": "INVALID_FORMAT",
      "message": "Postal code format is invalid."
    }
  ]
}
```

Here `errors[].code` is an **item-scoped validation rule code**, distinct from the top-level error `code`. Document both code spaces clearly so consumers do not confuse them. For instance, one top-level `VALIDATION_FAILED` error can contain two item errors `MIN_VALUE` and `INVALID_FORMAT`.

### Specific design decisions

- **`path`**: can use JSON Pointer per RFC 6901; `/items/0/quantity` points to the field in the JSON payload. If a framework emits `items[0].quantity`, that is a different convention—standardize on one.
- **`code`**: lets clients choose UI/logic by rule type without parsing `message`.
- **`message`**: intended for users, localizable; not guaranteed stable.
- **`parameters`**: contains only safe values needed by the UI (such as `minimum`, `maximum`), never secret rejected inputs.
- **Error ordering**: clients should not depend on ordering unless promised by contract.
- **Number of errors returned**: bound response size and validation time; if truncating the list, indicate it explicitly via an extension (such as `truncated: true`).
- **Deeply nested or special field names**: JSON Pointer escapes `~0` and `~1`; apply properly when used.

Some APIs choose `400` for all request validation, while others distinguish `400` (syntax errors) and `422` (syntactically valid content that cannot be processed). **Pick one convention and test it consistently**, avoiding variation across controllers.

## 9. When Do Extensions Leak Sensitive Data?

If a customer queries details of someone else's order and the API returns:

```json
{
  "code": "ORDER_ACCESS_DENIED",
  "detail": "Order for customerId=c-987 is currently in DELIVERED state",
  "resourceOwnerEmail": "other-user@example.test"
}
```

then even with HTTP status `403`, the body leaks data. Error codes and extension fields **do not bypass authorization controls**.

Principles:

1. **Authorize before constructing extensions** containing resource information. For callers unauthorized to know a resource exists, the API may return `404` or a neutral error per policy.
2. **Never return sensitive inputs** such as passwords, OTPs, access tokens, secret keys, or full financial data in `errors[].rejectedValue`.
3. **Never expose implementation details** like SQL table names, internal hostnames, stack traces, DSNs, file paths, or exception class names in `detail` or extensions.
4. **Limit cardinality and length** of extensions, especially error arrays; guard against oversized responses.
5. **Use a safe traceId** for operational support; a traceId must not grant direct log access without separate authentication.
6. **Choose an appropriate cache policy**, especially for account/order info; error responses may need `Cache-Control: no-store`.
7. **Assess timing/enumeration risks**: overly specific error codes may let attackers probe whether an account or email already exists.

### Login and lookup errors may need neutral messages

For example, if you must not reveal whether an email is registered, do not expose distinct public codes `USER_NOT_FOUND` and `PASSWORD_INCORRECT` that distinguish the two cases. Publish a single `INVALID_CREDENTIALS` type for both while secure internal logs record the real cause for investigation.

This **does not mean every security error must share one code**. For valid clients, `401`, `403`, and `429` should still be chosen according to HTTP semantics and published policy.

## 10. What Does “Stable” Mean for Error Codes?

**Stable** does not mean “never edit a word in documentation”. It means that once consumers rely on a published code/identifier, the provider preserves its **meaning**, **triggering conditions**, and **core handling semantics**, or manages changes through a versioned migration path.

Components to evaluate:

| Component | Usually compatible change | Potentially breaking change |
|---|---|---|
| `code` | Adding a new code for a new scenario when clients handle unknown codes | Renaming/changing an old code, reusing a code with a new meaning |
| `type` | Expanding documentation at the existing URI | Changing type URI/meaning without a contract transition |
| HTTP status | Adding a response for a new scenario with docs and upgraded consumers | Changing `409` to `200` or `500`, altering client flow |
| `title/detail` | Rewording, localizing, clarifying unstructured prose | Poorly designed clients break if parsing text; fix those clients |
| Optional extension | Adding a new member; clients ignore unknown fields | Changing `errors` type from array to object, changing measurement units |
| Contract-required extension | Adding non-breaking data under current schema | Removing a field clients rely on, changing semantics or nullability |
| Validation structure | Adding new rule types/valid paths with fallbacks | Abruptly switching `path` from JSON Pointer to dot notation |

Note: **adding a new code** can still impact clients using exhaustive switches without a default branch. Therefore SDKs/clients must include **unknown-code fallbacks** from day one. Providers must still document new codes in changelogs, compatibility tests, and release notices.

### Rules to put in the error catalog

- A published error code **must never be reassigned to a different meaning**.
- Codes may be **deprecated** and phased out over a timeline; never erase historical entries while consumers still depend on them.
- If changing error detection logic alters which code is returned, assess impact on real clients.
- When internal services change exceptions or data models, **public API mappings remain unchanged** if error semantics haven't changed.
- For major status/schema changes, use the API's designed versioning/cutover mechanism; do not tack `_v2` onto codes arbitrarily for every tweak.
- Type URIs and error docs must be governed with an **owner**, change history, and examples.

## 11. Examples of Compatible vs. Breaking Changes

### Example A — Changing message, keeping identity

Before:

```json
{"code":"INSUFFICIENT_STOCK","detail":"Not enough stock."}
```

After:

```json
{"code":"INSUFFICIENT_STOCK","detail":"Quantity exceeds the available amount."}
```

If clients rely on `code`, this is usually a machine-contract-compatible change. If a client parses `detail`, it depends on unstable prose and may break.

### Example B — Adding an optional extension

Before:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "type": "https://api.example.test/problems/insufficient-stock"
}
```

After:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "type": "https://api.example.test/problems/insufficient-stock",
  "items": [{"sku": "SKU-01", "maxAllowedQuantity": 3}]
}
```

Adding `items` can be compatible when the schema permits extensions and clients **ignore unknown fields**. When a new client wants to use `items`, it must still handle its **absence** in responses from older server versions.

### Example C — Changing data type (breaking)

```text
Old: "retryAfterSeconds": 30
New: "retryAfterSeconds": "30s"
```

Even though the field name stays the same, changing from number to string breaks clients with strict schemas/validation. To change representation, introduce a new versioned field with a deprecation path, or bump the API version per policy.

### Example D — Same code, different meaning (semantically breaking)

Originally `ORDER_STATE_CONFLICT` meant “cannot cancel because shipped”. Later the backend reuses the same code for “database deadlock”. The two cases require different actions: one needs user state resolution, while the other may warrant a retry. **Reusing the code** causes clients to misbehave even though the JSON remains valid.

## 12. How Should Clients Handle Unknown Codes?

A client must not assume every server `code` is known at compile time. Safe handling pattern:

```typescript
type Problem = {
  type?: string;
  title?: string;
  status?: number;
  detail?: string;
  code?: string;
  traceId?: string;
  errors?: Array<{ path?: string; code?: string; message?: string }>;
};

function handleApiProblem(httpStatus: number, problem: Problem) {
  switch (problem.code) {
    case "INSUFFICIENT_STOCK":
      return { kind: "EDIT_QUANTITY" as const };
    case "VALIDATION_FAILED":
      return { kind: "SHOW_FIELDS" as const, errors: problem.errors ?? [] };
    case "ORDER_STATE_CONFLICT":
      return { kind: "REFRESH_ORDER" as const };
    default:
      return genericActionForHttpStatus(httpStatus);
  }
}
```

`genericActionForHttpStatus()` must be defined by the application. For instance, `401` can guide re-authentication, `403` reports missing permission, `429` respects rate limits, and `5xx` shows a temporary outage notice and supports retrying **when safe**. Never automatically replay a payment solely because an unfamiliar code arrived.

Clients must rely on the **actual HTTP status**, never blindly trusting `problem.status` if the two values conflict. When Problem Details cannot be parsed, still handle the error by status and provide a useful fallback. If `Content-Type` is not `application/problem+json`, apply an appropriate parser/size limit instead of forcing every body through Problem Details parsing.

### Do not couple UI directly to internal structures

Use an adapter/SDK layer translating Problem Details into client actions/UI states. For example, `INSUFFICIENT_STOCK` might open a quantity selector in a retail app, while the same code in an admin backoffice might simply display a warning. **Code is the error identity**; presentation is the consumer's decision.

## 13. Localization: Messages Change, Codes Stay the Same

Multilingual APIs often want to display `detail` and `errors[].message` in the user's language. Two models exist:

- **Server-localized:** the client sends `Accept-Language`; the server picks a translation per locale/policy and returns `detail`.
- **Client-localized:** the server returns stable codes and typed parameters; the client looks up translations from its UI catalog.

Both are valid if goals and copy ownership are clear. Example with the same code:

```json
{
  "code": "DISCOUNT_CODE_EXPIRED",
  "title": "Discount code expired",
  "detail": "Mã ưu đãi đã hết hiệu lực."
}
```

and in another locale:

```json
{
  "code": "DISCOUNT_CODE_EXPIRED",
  "title": "Discount code expired",
  "detail": "The discount code has expired."
}
```

The client does not need specific prose to pick an action like “prompt for another code”. If a server-localized response is cacheable, configure `Vary: Accept-Language` and appropriate privacy/cache policies; never serve one user's translation or private content to another user.

**Never include locale as part of the error code**, such as `DISCOUNT_CODE_EXPIRED_VI`. Locale is a presentation dimension, not a new problem type.

## 14. Retries and Idempotency: Business Codes Do Not Replace Protocol Semantics

Suppose a client sends `POST /payments`, the server creates the payment, and the response times out. The client does not know whether the transaction succeeded. An error code like `UPSTREAM_TIMEOUT` (if the server did return a response) is not enough to guarantee the request can be resent without double-charging.

### Coordination rules

| Scenario | Typical status | Useful code/extension | What should the client do? |
|---|---|---|---|
| Invalid validation | `400/422` | `VALIDATION_FAILED`, `errors` | Fix input data |
| State conflict | `409` | `ORDER_STATE_CONFLICT` | Reload state and choose next step |
| ETag mismatch | `412` | May use `PRECONDITION_FAILED` | GET latest version, resolve conflict |
| Unauthorized | `403/404` | Neutral code per policy | Do not retry identically |
| Rate limited | `429` | `RATE_LIMITED` | Back off per `Retry-After` |
| Service temporarily overloaded | `503` | `SERVICE_UNAVAILABLE` | Bounded retry/failover when safe |
| Unexpected failure | `500` | `INTERNAL_ERROR`, `traceId` | Report error, investigate; cautious with POST |
| Payment already processed for idempotency key | Per request contract and original outcome | Appropriate transaction status code, no duplicate creation | Display/retrieve existing result |

If the API exposes a `retryable` extension, define **precisely under what conditions retrying is allowed**: whether an idempotency key is required, how long to wait, whether side effects may have happened, how many attempts are permitted, and when not to auto-retry.

`Retry-After` is already the standard HTTP header for retry delay hints; do not force clients to read `retryAfterSeconds` solely from the body unless the contract explicitly needs it and both values stay consistent.

### Idempotency keys are a separate contract

```http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-c42-123

{"orderId":"123","amountMinor":850000,"currency":"VND"}
```

The server must scope the key to principal/tenant/operation and request payload, manage in-progress/completed states, persist results durably, and handle retries after crashes. **An HTTP status or business error code alone never guarantees exactly-once execution** when external payment systems are involved.

## 15. Observing the System with Stable Error Codes

A stable error catalog is also the foundation for measuring API quality.

Example metric series:

```text
http_requests_total{route="/orders",method="POST",status="409"} 125
api_business_errors_total{route="/orders",code="INSUFFICIENT_STOCK"} 97
api_business_errors_total{route="/orders",code="ORDER_STATE_CONFLICT"} 28
```

These numbers are illustrative: 125 `409` requests can be broken down into concrete business causes. Operations sees business impact while HTTP metrics continue supporting status-based SLOs/alerts.

**Never put `detail`, `traceId`, email, order ID, or dynamic SKUs into metric labels**: they have high cardinality, inflate costs, and risk leaking data. Use only a controlled set of error codes, templated resource/route groups, and approved dimensions.

Separate:

- **HTTP SLIs:** 5xx rate, latency, timeouts, availability, rate limits.
- **Business SLIs:** business errors by code, rejections due to stockout, transactions failing business rules.
- **Security signals:** authorization failures, enumeration patterns, quota breaches.
- **Supporting telemetry:** trace ID, request ID, model/service revision (when needed), containing no secrets.

A client-induced validation error is not automatically a server availability failure; a 500 error must never be disguised as 200 to make SLOs look better.

## 16. Implementation in Java/Spring: Central Mapping from Domain to HTTP

In Spring Framework 6/Spring Boot 3, `ProblemDetail` provides Problem Details support. A maintainable design places **error codes and statuses in a catalog**, then uses `@RestControllerAdvice` to translate domain exceptions into HTTP responses.

### 16.1 — Enum-based catalog

```java
import java.net.URI;
import org.springframework.http.HttpStatus;

public enum ApiError {
    INSUFFICIENT_STOCK(
        "INSUFFICIENT_STOCK",
        HttpStatus.CONFLICT,
        "Insufficient stock",
        "insufficient-stock"
    ),
    ORDER_STATE_CONFLICT(
        "ORDER_STATE_CONFLICT",
        HttpStatus.CONFLICT,
        "Order state conflict",
        "order-state-conflict"
    ),
    ORDER_NOT_FOUND(
        "ORDER_NOT_FOUND",
        HttpStatus.NOT_FOUND,
        "Order not found",
        "order-not-found"
    );

    private final String code;
    private final HttpStatus httpStatus;
    private final String title;
    private final String slug;

    ApiError(String code, HttpStatus httpStatus, String title, String slug) {
        this.code = code;
        this.httpStatus = httpStatus;
        this.title = title;
        this.slug = slug;
    }

    public String code() { return code; }
    public HttpStatus httpStatus() { return httpStatus; }
    public String title() { return title; }
    public URI type() {
        return URI.create("https://api.example.test/problems/" + slug);
    }
}
```

`api.example.test` is an example domain; production must substitute a controlled domain with stable documentation. An enum catalog works well for small/medium systems; multi-team systems can use a centralized registry/schema definition and generate code from the contract under governance.

### 16.2 — Domain exceptions carry codes, not ad-hoc statuses

```java
public final class BusinessException extends RuntimeException {
    private final ApiError error;

    public BusinessException(ApiError error) {
        super(error.code());
        this.error = error;
    }

    public ApiError error() {
        return error;
    }
}
```

The business service decides the **error category**:

```java
if (availableQuantity < requestedQuantity) {
    throw new BusinessException(ApiError.INSUFFICIENT_STOCK);
}
```

The HTTP adapter decides the representation. Never let individual services return `ResponseEntity.ok(Map.of("success", false, ...))`; that spawns inconsistent error variants.

### 16.3 — Exception handler producing Problem Details

```java
import java.net.URI;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiProblemHandler {

    @ExceptionHandler(BusinessException.class)
    public ResponseEntity<ProblemDetail> onBusiness(BusinessException ex) {
        ApiError error = ex.error();

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                error.httpStatus(),
                "Cannot complete the operation in the current state."
        );

        problem.setType(error.type());
        problem.setTitle(error.title());
        problem.setProperty("code", error.code());

        String traceId = MDC.get("traceId");
        if (traceId != null && !traceId.isBlank()) {
            problem.setProperty("traceId", traceId);
            problem.setInstance(
                    URI.create("/problems/occurrences/" + traceId)
            );
        }

        return ResponseEntity.status(error.httpStatus())
                .contentType(MediaType.parseMediaType(
                        "application/problem+json"))
                .body(problem);
    }
}
```

The code above illustrates **separation of concerns**, not a complete runnable application: classes belong in proper packages, logging/tracing components must be configured, and security and validation need their own handlers/policies. When placing trace IDs in URIs, ensure the value was generated and normalized by a trusted component (never verbatim from an untrusted client header), has valid URI syntax, and leaks no secrets. Do not claim `instance` is dereferenceable if the API has not implemented a resolution endpoint for that URI; `instance` is purely an identifier, not necessarily a fetchable public URL.

In Spring, extensions added via `problem.setProperty(...)` are normally serialized by Jackson alongside standard fields when `ProblemDetail` support is configured. Write **contract tests against actual JSON responses** to verify the wire format.

### 16.4 — Validation errors with structured extensions

If an API picks `422` for semantic validation in MVC, it can map `MethodArgumentNotValidException` in advice:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;

@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> onValidation(
        MethodArgumentNotValidException ex) {

    ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.UNPROCESSABLE_ENTITY,
            "Data does not satisfy published constraints."
    );

    p.setType(URI.create(
            "https://api.example.test/problems/validation-failed"));
    p.setTitle("Validation failed");
    p.setProperty("code", "VALIDATION_FAILED");

    var errors = ex.getBindingResult().getFieldErrors().stream()
            .map(field -> Map.of(
                    "path", field.getField(),
                    "code", "INVALID_VALUE"
            ))
            .toList();

    p.setProperty("errors", errors);

    return ResponseEntity.status(HttpStatus.UNPROCESSABLE_ENTITY)
            .contentType(MediaType.parseMediaType(
                    "application/problem+json"))
            .body(p);
}
```

This is an **illustrative method inside the same or a suitable `@RestControllerAdvice` class**, not a standalone Java file. `field.getField()` returns Spring's field path, **not a JSON Pointer**; if the API commits to RFC 6901 `path` values, build a converter and test escaping/array indices instead of copying the raw string. Never expose `rejectedValue` from binding errors, as it may contain secrets/PII.

If the API's validation convention uses `400`, keep `400` and document consistently; `422` here simply demonstrates one valid design. In production, also handle JSON parse errors, media types, authentication, authorization, `If-Match`, and infrastructure errors with their proper semantics—never lump every exception into `BusinessException`.

## 17. Avoiding Common Spring Implementation Mistakes

| Anti-pattern | Problem | Better practice |
|---|---|---|
| Catching every `Exception` and returning `200` | Hides 4xx/5xx, misleads clients and metrics | Map accurate statuses; safe 500 fallback |
| Using `ex.getMessage()` as `code` | Messages vary and leak details | Stable code catalog |
| Each controller builds a different error body | Clients must parse multiple schemas | Shared problem mapper/advice |
| Putting domain entities into extensions | Accidentally leaks fields, couples schema to entity | Controlled extension DTOs |
| Catching `SecurityException` and returning `400` | Wrong auth/forbidden semantics, may bypass filters | Respect Spring Security entry point/handlers |
| Turning every validation error into `500` | Clients cannot fix requests, distorts SLOs | Separate syntax and semantic validation |
| Returning `status: 409` in JSON while HTTP is `200` | Contradictory contract | Align actual HTTP status and body |
| Promising JSON Pointer while copying Bean Validation field names | Breaks on nested/array/escaped property names | Normalize paths and test |
| Trusting `traceId` from unverified headers | Enables injection, corrupts logs/traces | Only use IDs set by trusted tracing systems |
| Custom handler catches all framework errors | May alter 401/403/405/415 behavior | Define handler boundaries, write integration tests |

For authenticated endpoints, note that some `401/403` errors originate in the **security filter chain** before reaching controllers. `@RestControllerAdvice` does not automatically handle all of them; configure entry point / access denied handlers for a consistent representation while preserving `WWW-Authenticate` and HTTP rules.

## 18. OpenAPI: Bringing Codes and Extensions into the Public Contract

Describe a **shared schema** for Problem Details, then specify extensions per error type. The OpenAPI 3.1 example below is an **excerpt**, not a complete specification:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    post:
      summary: Create order
      responses:
        "201":
          description: Order created
        "409":
          description: Cannot create due to state conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
              examples:
                insufficientStock:
                  value:
                    type: https://api.example.test/problems/insufficient-stock
                    title: Insufficient stock
                    status: 409
                    code: INSUFFICIENT_STOCK
                    detail: Insufficient stock available.

components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
          description: Stable machine error code per error catalog
        traceId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
      additionalProperties: true
```

Notes:

- `required: [type,title,status,code]` is **this API's own choice**; RFC 9457 does not require all four fields in every representation.
- `additionalProperties: true` permits new extensions; clients must ignore unknown properties while still validating fields they actually consume.
- Restricting `status` to 400–599 is a design choice for an **error schema** used on 4xx/5xx; structurally Problem Details is not strictly limited to these codes, though errors are its typical use.
- Other responses like `400`, `401`, `403`, `422`, `429`, `500`, plus success request/response schemas and security schemes, must be added per real endpoint.
- If `INSUFFICIENT_STOCK` always includes `items`, describe that constraint with a specialized schema or schema conditional rather than relying only on examples.
- Each published `code` needs documentation: status, type, triggering conditions, extensions, and client handling strategy.

### The catalog is a contract, not mere documentation

You can maintain a structured table/definition for the error catalog and derive docs, enums, and contract tests from it. However, small APIs do not need complex code-generation pipelines. What matters is avoiding **contradictory definitions** across Spring, OpenAPI, and SDKs.

## 19. Testing Stable Error Contracts

A test asserting only `status().isConflict()` does not prove consumers receive the contracted code and extensions. Verify **actual status, media type, stable type/code, schema, and security conditions**.

### Test matrix

| Scenario | Status | Key assertions |
|---|---|---|
| Create order when out of stock | `409` | `code=INSUFFICIENT_STOCK`, accurate `type`, no order created |
| Create order with negative quantity | `422` per convention | `code=VALIDATION_FAILED`, `errors` has right path/rule, no rejected value leaked |
| Read nonexistent order | `404` | `code=ORDER_NOT_FOUND`, never `200 + success:false` |
| Write with stale `If-Match` | `412` | No data overwritten; consistent error code/type if present |
| Missing token | `401` | Appropriate `WWW-Authenticate`, body reveals no secrets |
| Unauthorized to read another user's order | `403` or `404` | Reveals neither owner nor order state |
| Exceeding rate limit | `429` | `Retry-After` if published; `code=RATE_LIMITED` |
| Temporary dependency failure | `503` when appropriate | Stable `code`, no stack trace, clear retry contract |
| Unexpected failure | `500` | No SQL, hostname, internal info; controlled trace ID |
| Adding a new optional extension | Preserves old status | Old client version ignores the new field |
| Receiving an unknown `code` | Per HTTP | Client falls back without crashing or auto-retrying side effects |
| Localized messages | Preserves status/code/type | `detail` changes language while logic branch stays unchanged |

### Spring MockMvc example

Suppose the test setup provides `mockMvc` and a fixture triggering the out-of-stock case:

```java
mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "customerId": "c-42",
              "items": [{"sku": "SKU-01", "quantity": 8}]
            }
            """))
    .andExpect(status().isConflict())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.parseMediaType("application/problem+json")))
    .andExpect(jsonPath("$.status").value(409))
    .andExpect(jsonPath("$.code").value("INSUFFICIENT_STOCK"))
    .andExpect(jsonPath("$.type").value(
        "https://api.example.test/problems/insufficient-stock"));
```

This test only illustrates HTTP assertions. Add repository or integration fixture checks confirming **no order was created** on rejection, idempotency tests on retry, and checks that no sensitive data appears in extensions.

### Long-term value contract tests

- **Snapshot/golden tests:** detect unintended changes in field structure/types; do not pin `detail` when localization applies.
- **Schema tests:** verify optional/required rules, validation paths, and type-specific extensions.
- **Consumer contract tests:** run old SDKs against new codes and new fields to confirm fallback handling.
- **Security tests:** ensure cross-tenant orders/documents never leak in `detail` or `items`.
- **Resilience tests:** retries, timeouts, duplicate requests, `429/503` responses.
- **Documentation consistency tests:** verify `code` values emitted by controllers/advice exist in the catalog/OpenAPI.

Do not write tests that merely mirror the current implementation. Tests add value when verifying the **external contract** and conditions that actually break clients.

## 20. Extended Scenario: Multi-Service Systems and API Gateways

When requests pass through a gateway, Order Service, Inventory Service, and Payment Service, each layer has its own internal exceptions and error codes. Public responses must never forward raw `JavaClassNotFoundException` or dependency-vendor-specific codes.

```mermaid
sequenceDiagram
  participant C as Client
  participant G as API Gateway
  participant O as Order API
  participant I as Inventory Service
  C->>G: POST /orders
  G->>O: Request + trusted identity
  O->>I: Reserve stock
  I-->>O: STOCK_TOO_LOW (internal)
  O->>O: Map to INSUFFICIENT_STOCK
  O-->>G: 409 Problem Details + code
  G-->>C: 409 Problem Details + code
```

### Integration boundary rules

1. Internal services may use private codes; **the public API owns public codes and mappings**.
2. Never blindly pass through dependency errors if doing so exposes internal details, permissions, or breaks the committed contract.
3. The gateway must **preserve actual HTTP statuses**, required headers, and valid error schemas; avoid rewriting every error response to 200.
4. When the gateway generates its own errors (quotas, auth, upstream unavailable), define the edge error catalog / Problem Details and unify correlation IDs.
5. Distinguish **business content errors** (e.g., stockout) from **upstream infrastructure failures** (e.g., timeout) when picking `409` vs. `503/504` by role.
6. Maintain traceability from public `code/type` to internal causes in secure logs without forcing consumers to know internal topology.

## 21. Case Study: Upgrading an API Using Ad-Hoc Error Codes

Suppose a legacy system returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"ok":false,"message":"Stock not enough","error":1042}
```

Another endpoint returns:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"errorCode":"LOW_STOCK","description":"Not enough stock"}
```

Same scenario, different statuses and schemas. Clients have to inspect multiple fields, with no stable extensibility rules.

### Redesign plan

1. **Survey consumers:** inventory which apps check number `1042`, prose text, or `400/200`; gauge risk of contract changes.
2. **Define public error type:** `INSUFFICIENT_STOCK`, HTTP 409, and a stable type URI, with extensions exposing only authorized inventory details.
3. **Adopt standard schema:** `application/problem+json`; `code` extension for clients, `traceId` for support, `items` where appropriate.
4. **Create boundary mappings:** translate internal exceptions/codes into uniform Problem Details; eliminate ad-hoc controller shapes.
5. **Document:** update OpenAPI, error catalog, and SDK upgrade guides with request/response examples.
6. **Plan compatible migration:** changing 200 to 409 is observable to clients; use approved versioning/cutover or coordinated upgrades rather than silent flips.
7. **Test and observe:** contract tests for old/new clients, metrics by HTTP status and business code, monitor parsing errors during rollout.
8. **Remove legacy mappings** once consumers migrate, keeping deprecated codes in historical records for tracing.

### Expected outcome

Legacy clients follow a clear transition plan, while new clients can:

- Rely on HTTP `409` to recognize the request failed due to a conflict.
- Rely on `INSUFFICIENT_STOCK` to present a quantity-adjustment step.
- Use `items` if authorized and present, without crashing if omitted.
- Contact support with `traceId`, without reading internal exceptions.

## 22. Practice Exercises

### Exercise A — Designing a catalog

For an e-commerce API, build a catalog covering these scenarios:

1. Creating an order when an SKU is out of stock.
2. Updating a shipped order back to `PENDING`.
3. Applying an expired promo code.
4. Sending malformed JSON.
5. User lacks permission to read an order.
6. Sending `POST /payments` with the same idempotency key but a different payload.
7. API receives too many requests.
8. Database is temporarily unavailable.

For each case, specify **HTTP status, type URI, code, title, needed extensions, forbidden disclosures, and client action**. Ensure codes never overlap across distinct meanings and infrastructure errors never masquerade as validation errors.

### Exercise B — Identifying compatibility

Classify these changes as compatible, risky, or breaking, and explain why:

- Adding an optional `traceId` to Problem Details.
- Renaming `code` from `INSUFFICIENT_STOCK` to `OUT_OF_STOCK`.
- Changing `detail` from Vietnamese to English based on `Accept-Language`.
- Changing `errors` from an array to an object map.
- Adding code `DISCOUNT_CODE_REVOKED` for a new business scenario.
- Changing HTTP status from `409` to `200` while keeping `code`.
- Deleting a deprecated code before old clients finish upgrading.

**Hints:** adding optional fields can be compatible if consumers ignore unknown fields; renaming codes or changing field types usually breaks contracts; changing text should not break well-designed clients; new codes require fallbacks; changing 409 to 200 is a major change to HTTP behavior.

### Exercise C — Writing Spring tests

Extend `@RestControllerAdvice` to:

1. Map `OrderNotFoundException` → `404` with `code=ORDER_NOT_FOUND`.
2. Map `InsufficientStockException` → `409` with `code=INSUFFICIENT_STOCK` and accurate `type`.
3. Map validation errors per your chosen `400` or `422` convention, with `errors` as an array.
4. Prevent leaking `rejectedValue` when input holds sensitive data.
5. Use MockMvc to assert **actual HTTP status**, `Content-Type`, body `status`, `code/type`, and unchanged repository state on error.

### Exercise D — Designing a resilient client

Write a client handling at least three known `code` values; for unknown codes, fall back to the HTTP status and retain `traceId` for support. Test with a response from a newer server adding an extension unknown to the old client, and with a response missing `detail`.

## 23. Checklist Before Publishing an Error Contract

- [ ] Every error returns a **real HTTP status**, never wrapping all failures inside HTTP 200.
- [ ] Business codes represent **consumer-meaningful problem types**, not prose messages, exception classes, or dynamic IDs.
- [ ] The catalog specifies owner, type URI, status, code, meaning, triggering conditions, and client action.
- [ ] `type`, `code`, and HTTP status do not contradict; standard Problem Details fields follow proper semantics.
- [ ] Extensions have explicit types, presence conditions, authorization scopes, and nullability rules.
- [ ] Validation errors use consistent path/rule structures; never leak rejected secrets.
- [ ] Clients ignore unknown extensions and fall back cleanly on unrecognized `code` values.
- [ ] Localized messages do not alter codes or branching rules.
- [ ] Retries and `Retry-After` coordinate with idempotency; never blindly retry operations with side effects.
- [ ] `traceId` supports observability without acting as a credential or leaking private data into metric labels.
- [ ] Gateways, Spring handlers, and downstream mappings preserve consistent statuses, headers, and schemas.
- [ ] OpenAPI lists error responses, Problem Details, codes, extensions, and relevant examples.
- [ ] Tests verify actual HTTP status, body, type/code, and **absence of side effects** on failure.
- [ ] Changes to codes/schemas/statuses undergo compatibility reviews, changelogs, and migration planning.
- [ ] Security checks inspect `detail`, `errors`, `items`, and logs—not merely status codes.
- [ ] Retired codes remain documented in history and are never reused for different meanings.

## 24. Core Takeaway

**HTTP status answers “how was the HTTP request handled?”, the business error code answers “what kind of problem occurred?”, and extensions provide structured data helping the client act on the specific case.** All three complement—never replace—each other.

To make a REST API easy to integrate and evolve, keep `code/type` stable, allow `title/detail` to be rephrased or localized, standardize `errors` and authorization-scoped extensions, and maintain fallbacks for new codes. Implement mappings at the API boundary using Spring `ProblemDetail`, publish them in OpenAPI, and contract-test statuses, payloads, and behavior. An error code is only truly valuable when **consumers can depend on its meaning without being surprised by internal changes**.
