# Separating Human Messages from Machine-Readable Client Codes

## 1. Why Is a Human-Readable Message Not Enough for a REST API?

In a web application, an API may reject order creation because a product lacks sufficient stock, input data is invalid, or the customer is unauthenticated. End users need a clear message such as **“This product is currently out of stock”** to understand the problem. Meanwhile, the calling program needs a **stable, structured signal** to pick the right action: highlight a form field, refresh inventory, display a sign-in button, or retry later.

If a client depends on natural-language prose to decide behavior, a wording tweak or language change causes logic to stop working even though the error meaning stayed identical. This is the root of many REST API integration bugs: **treating human-facing messages as machine-facing contracts**.

This lesson belongs to the **API Errors** chapter of the `INTEGRATION_API_REST` course module. The module scope covers designing REST APIs around resources, URIs, HTTP methods, status codes, and data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

After this lesson, learners can:

- Distinguish **HTTP status**, **machine-readable error type**, **business error code**, **human message**, and **diagnostic data**.
- Design error responses using **Problem Details for HTTP APIs (RFC 9457)** with `type`, `title`, `detail`, and deliberate extensions.
- Build a stable error code catalog that supports versioning and content localization.
- Write clients that branch on codes/types rather than string-matching prose.
- Design contract tests, unknown-code handling, error data security, and monitoring.

## 2. Anti-Pattern: Clients Branching on Message Strings

Suppose the order creation endpoint returns an error:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "message": "Product out of stock"
}
```

The mobile app handles it like this:

```javascript
if (error.message === "Product out of stock") {
  showStockUpdateAction();
} else {
  showGenericError();
}
```

Once the content team changes the copy to “Sorry, remaining stock cannot fulfill your order”, or the server returns Vietnamese for another user, the condition no longer matches. The client falls back to a generic error path or prompts unnecessary retries.

It gets even worse if the API returns all errors as:

```json
{
  "success": false,
  "message": "An error occurred"
}
```

Now the client cannot distinguish input errors, state conflicts, rate limits, or server outages. If the HTTP status is always 200, monitoring middleware, retry policies, and caches also struggle to interpret results accurately.

**Principle:** display text is free to evolve for context, tone, localization, and UX. Program logic must rely on **published identifiers, statuses, and data fields in the contract**.

## 3. Five Components Commonly Confused

| Component | Intended for whom? | Role | Example | Usable as a handling key? |
| --- | --- | --- | --- | --- |
| **HTTP status** | HTTP clients, gateways, observability | Broad HTTP semantic class | `409 Conflict`, `422 Unprocessable Content` | Yes, for general protocol handling |
| **Problem type** | Integration clients and API docs | Identifies a specific **problem kind** | `https://api.example.test/problems/order/out-of-stock` | **Yes**, this is the primary Problem Details identifier |
| **Domain error code (extension)** | SDKs/clients, operations | Short stable name per the API's own contract | `order.out_of_stock` | Yes, when specified as stable |
| **`title` / `detail` / message** | Users, support, developers reading errors | Natural-language explanation | “Insufficient stock to complete order” | **Never** use for branching |
| **Trace/request ID** | Support, operations, logging systems | Locate the exact occurrence in logs/traces | `req-82f0` | Never use for business decisions |

A `409` can correspond to multiple specific failures: stockout, order in a non-editable state, or an existing order key. **HTTP status alone is not enough for the client to pick the exact UI recovery**, yet it remains essential for knowing the error category. Conversely, `order.out_of_stock` does not replace HTTP status; responses still must convey accurate protocol semantics.

Example of a sound contract:

```json
{
  "type": "https://api.example.test/problems/order/out-of-stock",
  "title": "Out of stock",
  "status": 409,
  "detail": "An item in your order no longer has enough available quantity.",
  "instance": "/orders",
  "code": "order.out_of_stock",
  "traceId": "req-82f0"
}
```

Here `code` and `traceId` are **API-defined extension fields**. `type` is the RFC 9457 error type identifier. If an API provides both `type` and `code`, publish their mapping rule and designate **one canonical identifier** so the two values never diverge.

## 4. The Problem Details Model per RFC 9457

RFC 9457 specifies a reusable way to represent HTTP error info, typically using media type `application/problem+json`. Standard members have distinct meanings:

| Field | Meaning in Problem Details | Design guidance |
| --- | --- | --- |
| `type` | URI reference identifying the problem type; defaults to `about:blank` if omitted | For business errors needing custom handling, use a stable URI, documented if possible |
| `title` | Short, readable summary of the error type | Localizable; usually invariant across occurrences except localization |
| `status` | HTTP code used for this occurrence; particularly useful if content is stored/detached from HTTP | When sending an HTTP response, must match the response status line |
| `detail` | Specific explanation for this occurrence | Context-dependent, avoid exposing sensitive data |
| `instance` | URI reference identifying the occurrence or failure location | May be the request URI or a dedicated incident URI per contract |
| Extension members | Application-defined fields | E.g. `code`, `errors`, `traceId`, `retryable` only when truly needed |

Not all of these members are **mandatory** in every Problem Details object under the RFC. An API can adopt a **stricter contract profile** requiring `type`, `title`, `status`, and `code` to simplify client integration. When `type` is omitted, its semantic default is `about:blank`, usually reflecting only the generic HTTP status; thus it is insufficient for domain errors requiring custom handling.

**Important:** RFC 9457 directs clients to use `type` as the primary error type identifier. `title` and `detail` are written for humans. Never infer error kinds from wording, message ordering, or translated states.

### Complete response example

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en-US
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order/out-of-stock",
  "title": "Out of stock",
  "status": 409,
  "detail": "An item in your order no longer has enough available quantity.",
  "instance": "/orders",
  "code": "order.out_of_stock",
  "traceId": "req-82f0"
}
```

The example picks `Cache-Control: no-store` because the response may involve private order state and should not be cached for replay. Headers and cache policies must fit actual data; not every Problem Details response strictly needs `no-store`.

### Is a separate `message` field still needed?

If `title` and `detail` are already used, repeating the same content in a `message` field is usually unnecessary. Adding `message` can be considered for legacy client compatibility, provided you clearly state which field is canonical and plan to phase out duplication. Never create `message`, `errorMessage`, `description`, and `reason` fields all holding nearly identical prose.

## 5. How Do HTTP Statuses and Domain Error Codes Work Together?

The HTTP status expresses the **protocol-level error class**. The business code/type expresses **what specifically went wrong**.

| HTTP status | Illustrative error type/code | Client action possible |
| --- | --- | --- |
| `400 Bad Request` | `request.malformed_json` | Fix request construction; log client bug if needed |
| `401 Unauthorized` | `auth.authentication_required` | Run login/credential refresh flow per contract |
| `403 Forbidden` | `auth.insufficient_permission` | Show missing permission; do not loop the same request |
| `404 Not Found` | `resource.not_found` | Show resource nonexistent or inaccessible |
| `409 Conflict` | `order.out_of_stock` | Reload product availability, prompt quantity edit |
| `409 Conflict` | `order.state_conflict` | Refresh order and re-evaluate allowed actions |
| `412 Precondition Failed` | `resource.version_mismatch` | Re-GET resource/ETag and resolve conflict |
| `415 Unsupported Media Type` | `request.unsupported_media_type` | Switch serialization and `Content-Type` per contract |
| `422 Unprocessable Content` | `validation.failed` | Highlight failing fields and ask user to fix |
| `429 Too Many Requests` | `rate_limit.exceeded` | Wait per `Retry-After` if present, bounded backoff |
| `503 Service Unavailable` | `service.temporarily_unavailable` | Show temporary outage notice; retry if safe |

The codes in the middle column are **illustrative designs**, not an HTTP-standardized list. An API can choose another naming convention as long as it is consistent, clearly documented, and long-lived.

Status selection must still be accurate:

- Unparseable JSON generally uses **400**; syntactically valid bodies failing validation can use **422** per contract.
- Unsupported request media type uses **415**, whereas response formats failing the `Accept` header relate to **406**.
- Valid requests conflicting with resource state are typically **409**; failed `If-Match` is **412**.
- Never use `422` to mask database errors, timeouts, or server bugs. Server faults need appropriate **5xx** statuses.
- When returning **401** under HTTP authentication requiring a challenge, include `WWW-Authenticate` per spec; domain codes do not replace this header.

**Client-facing codes are not meant to override HTTP semantics.** Returning HTTP 200 with `{"code":"order.out_of_stock"}` still misleads HTTP clients, proxies, and monitoring tools into thinking the request succeeded.

## 6. Designing Stable Error Codes from the Start

A system may choose the **`type` URI as the canonical identifier**, with short `code` values as an alias for SDKs/mobile. For example:

```text
Problem type:
  https://api.example.test/problems/order/out-of-stock

Code extension:
  order.out_of_stock

HTTP status:
  409

Documented meaning:
  The order cannot be completed because available stock does not meet the demand.

Recommended client action:
  Refresh product availability and allow the user to adjust the order.
```

### Naming rules

1. **Express business meaning**, never internal exception or method names. `order.out_of_stock` is far clearer than `DatabaseLockException`.
2. **Do not mix display language into codes.** `order.het_hang` isn't technically fatal, yet creates friction across multilingual teams; a consistent naming convention eases collaboration.
3. **Never reuse a code for a new meaning.** If two cases require different actions, define distinct error types; never silently repurpose an old code.
4. **Group errors by namespace.** For example `auth.*`, `validation.*`, `order.*`, `payment.*`, `rate_limit.*`.
5. **Keep codes stable across versions.** Wording, language, punctuation, and support details may change; code meaning and handling branches must follow compatibility rules.
6. **Document the paired HTTP status** and recommended client behavior. A code name without semantics is incomplete.

Avoid splitting codes too finely like `order.out_of_stock_warehouse_1` when clients don't distinguish them; equally avoid lumping everything into `business.error`, which forces clients back to reading `detail`.

### Error catalog as a contract

| Type URI | Code | Status | Client contract | What can be localized? |
| --- | --- | --- | --- | --- |
| `/problems/order/out-of-stock` | `order.out_of_stock` | 409 | Refresh stock/order data before continuing | `title`, `detail`, button labels |
| `/problems/order/state-conflict` | `order.state_conflict` | 409 | Re-GET order and inspect allowed actions | State descriptions |
| `/problems/validation-failed` | `validation.failed` | 422 | Iterate `errors[]` to highlight fields | Per-field messages |
| `/problems/rate-limit` | `rate_limit.exceeded` | 429 | Wait per rate-limit policy | Wait-time messages |
| `/problems/service-unavailable` | `service.temporarily_unavailable` | 503 | Retry/backoff if safe; display fallback notice | User-facing notice |

The `/problems/...` paths in the table are relative shorthand for readability; on the wire, use full stable URIs such as `https://api.example.test/problems/order/out-of-stock`. That URI can link to docs explaining meaning, extensions, and handling. Never embed request IDs, language, tenant IDs, or timestamps inside the **type URI**, as that mints unbounded identifiers for a single error type.

## 7. Two Messages in Different Languages, Same Code for Handling

Suppose the same “out of stock” situation occurs. The server can choose display language from `Accept-Language`, account settings, or the application default.

### Vietnamese user

```http
POST /orders HTTP/1.1
Accept-Language: vi-VN
Content-Type: application/json

{"items":[{"sku":"BOOK-01","quantity":5}]}

HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi-VN

{
  "type": "https://api.example.test/problems/order/out-of-stock",
  "title": "Không đủ hàng",
  "status": 409,
  "detail": "Không thể đặt đủ số lượng sản phẩm đã chọn.",
  "code": "order.out_of_stock"
}
```

### English user

```http
POST /orders HTTP/1.1
Accept-Language: en-US
Content-Type: application/json

{"items":[{"sku":"BOOK-01","quantity":5}]}

HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en-US

{
  "type": "https://api.example.test/problems/order/out-of-stock",
  "title": "Out of stock",
  "status": 409,
  "detail": "The requested quantity is not currently available.",
  "code": "order.out_of_stock"
}
```

The two responses differ in `title`/`detail`, yet share identical status, `type`, and `code`. The client triggers the exact same logic branch regardless of language.

**Note:** the HTTP snippets above group request and response to illustrate a single exchange; in the real protocol, request and response are separate messages. URLs and SKUs are illustrative data.

### Localization must never alter logic

- `type` and `code` **must not vary by language**. Never mint `order.out_of_stock_vi` and `order.out_of_stock_en`.
- Use internal message keys to look up localized resources, e.g., `problems.order.outOfStock.title`, without **confusing i18n keys with public API error codes**.
- Support clear language fallbacks when a translation is missing; set `Content-Language` to match the language actually returned.
- Avoid raw string concatenation of product names or user input into messages; use templates and proper escaping when rendering.
- When error responses vary by `Accept-Language`, consider `Vary: Accept-Language` and appropriate caching policies; responses containing private details usually require `Cache-Control: private` or `no-store` as appropriate.

A system can also have the server return safe technical messages while the client translates locally by `code`. That works well when the SDK/app owns the translation table; include a fallback for new error codes and never infer meaning from server prose.

## 8. Field-Level Errors: Dedicated Machine Codes, User-Facing Messages

For an order creation operation:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "cus-128",
  "items": [
    {"sku": "BOOK-01", "quantity": 0},
    {"sku": "", "quantity": 2}
  ]
}
```

Per the example API's convention, JSON parses cleanly yet fails validation and returns **422 Unprocessable Content**:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Invalid data",
  "status": 422,
  "detail": "Please review the highlighted fields.",
  "code": "validation.failed",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "validation.min",
      "message": "Quantity must be at least 1.",
      "parameters": {"min": 1}
    },
    {
      "pointer": "/items/1/sku",
      "code": "validation.required",
      "message": "SKU is required."
    }
  ]
}
```

`errors`, `pointer`, `code`, `message`, and `parameters` above are **API-defined extensions**. RFC 9457 does not mandate a field-error list with this structure. When using JSON Pointer for `pointer`, follow JSON Pointer escaping rules; a Bean Validation path like `items[0].quantity` must be mapped properly to `/items/0/quantity`.

On the client:

- Use `code = validation.failed` to identify this as a form error.
- Use `pointer` to locate the UI input control to highlight.
- Use `errors[i].code` and `parameters` to render localized errors in the client's language if needed.
- Use `message` or `detail` as human-readable text when the client lacks a local translation table.

**Never use message to locate field names**, such as matching “Quantity must be...”. Messages can be reworded while paths and error codes stay stable.

### How much detail should be returned?

Never return the full invalid field value if it is private data. Indicate the location and cause only to the extent needed. For example, password or token format errors should show a safe notice, avoiding turning responses into an oracle for auth rules. For business data that must stay hidden (stock, quotas, user lists), extension fields must also respect caller permissions.

## 9. Client Decision Flow

For error responses, clients should separate **general protocol handling** from **specific error-type actions**.

```mermaid
flowchart TD
    A["Receive unsuccessful HTTP response"] --> B{"Content-Type is Problem Details<br/>and body is readable?"}
    B -- "Yes" --> C["Extract known type/code"]
    B -- "No" --> D["Use HTTP status + safe fallback"]
    C --> E{"Error identifier in contract?"}
    E -- "Yes" --> F["Run specific action"]
    E -- "No" --> D
    F --> G["Display title/detail or translation"]
    D --> H{"HTTP status class?"}
    H -- "4xx" --> I["Prompt to fix request / sign in / reload"]
    H -- "429/5xx" --> J["Temporary notice; retry if safe"]
    I --> K["Safe default message"]
    J --> K
```

TypeScript snippet illustrating a client branching on `type`:

```typescript
type ApiProblem = {
  type?: string;
  title?: string;
  status?: number;
  detail?: string;
  code?: string;
  traceId?: string;
  errors?: Array<{
    pointer?: string;
    code?: string;
    message?: string;
  }>;
};

const OUT_OF_STOCK =
  "https://api.example.test/problems/order/out-of-stock";
const VALIDATION_FAILED =
  "https://api.example.test/problems/validation-failed";

async function handleApiError(response: Response): Promise<void> {
  const contentType = response.headers.get("content-type") ?? "";
  let problem: ApiProblem | null = null;

  if (contentType.toLowerCase().includes("application/problem+json")) {
    try {
      problem = (await response.json()) as ApiProblem;
    } catch {
      // Body unreadable: still handle by HTTP status.
    }
  }

  switch (problem?.type) {
    case OUT_OF_STOCK:
      showStockUpdateAction();
      return;
    case VALIDATION_FAILED:
      showFieldErrors(problem?.errors ?? []);
      return;
    default:
      break;
  }

  // Fallback for new types, invalid bodies, or proxy-altered responses.
  if (response.status === 401) {
    promptSignIn();
  } else if (response.status === 429 || response.status >= 500) {
    showTemporaryError();
  } else {
    showSafeGenericError(problem?.detail);
  }
}
```

This is **illustrative code**; `showStockUpdateAction`, `showFieldErrors`, and UI functions are fictional application helpers. In production, handle `response.ok`, `Content-Type` parameters, untrusted JSON, schema validation, and safe text rendering policies. Never interpolate untrusted `detail` strings unescaped into HTML.

**Fallback rule:** an API can introduce new error types in the future. Old clients must not crash on an unrecognized `type`/`code`, missing optional fields, or HTML error pages from a gateway. HTTP statuses and generic messages allow graceful degradation.

## 10. Error Codes and Retry / Idempotency Strategies

An error code helps pick an action, but there is no rule “always retry every request on 5xx”. Combine the HTTP method, safe repeatability, deadlines, and transaction context.

| Scenario | Client handling | Notes |
| --- | --- | --- |
| `validation.failed` with 422 | Ask user to fix data | Resending identically rarely helps |
| `order.out_of_stock` with 409 | Refresh item availability, allow adjustment | Do not auto-increase quantity or place another order |
| `resource.version_mismatch` with 412 | Re-GET resource/ETag, resolve conflict | Do not endlessly retry the same stale `If-Match` |
| `auth.authentication_required` with 401 | Follow authentication flow | Avoid infinite token refresh loops |
| `rate_limit.exceeded` with 429 | Wait per `Retry-After` if present; jittered backoff | Respect quotas, prevent retry storms |
| `service.temporarily_unavailable` with 503 | Show temporary notice; retry when safe | May include `Retry-After` |
| Timeout after `POST /orders` | Check outcome via idempotency key / order ID | Server may have committed even if client saw no response |

Especially for order creation, payments, or state mutations, **losing connection after sending a request does not tell whether the server committed**. Idempotency keys, deduplication constraints, and status lookup endpoints belong to a separate contract. Even with accurate error codes, re-sending `POST` without deduplication can trigger duplicate side effects.

Never treat an extension field `retryable: true` as a “mandatory retry command” without checking method, attempt limits, backoff, and safe repeatability. That field should only be a well-defined hint; clients still need their own policies.

## 11. Security: Stable Codes Do Not Mean Exposing Every Cause

An API must explain enough for clients to act, yet **must never use error responses to leak internal information**.

### Content that must NOT appear in `detail`

- Stack traces, exception class names, SQL, table schemas, internal hostnames, and filesystem paths.
- Passwords, access tokens, refresh tokens, API keys, secrets, payment card info.
- Personal data or data belonging to another tenant.
- Sensitive values the caller lacks permission to see, even indirectly through differing error codes.

For example, login or password-recovery flows typically avoid revealing whether an account exists. If security policy requires returning one shared error type for “unregistered email” and “wrong password”, use a general type like `auth.invalid_credentials` with a neutral message. Never emit fine-grained codes that allow account enumeration.

A response for a server failure:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Request could not be completed",
  "status": 500,
  "detail": "Please try again later or contact support.",
  "code": "service.internal_error",
  "traceId": "req-f92c"
}
```

Server logs can record the exception and stack trace under access controls, tagged with `traceId` for lookup. Public responses need only safe info. Never send exception names like `NullPointerException`, DB connection strings, or infrastructure details to clients.

### Access rights and differences between errors

An authenticated endpoint can reject **before** validating the body. There is no requirement that unauthorized requests reveal data validation codes. Authorization is checked at the resource/object level; clients must not infer resource IDs or other users' identities from error codes. Consider returning 404 to conceal resource existence under certain access policies.

## 12. Java/Spring Implementation Example: Stable Codes, Translated Messages

With Spring Boot 3 / Spring Framework 6+, you can use `ProblemDetail` and `@RestControllerAdvice`. Domain error codes should be defined independently of display messages. The business layer throws semantic exceptions; the HTTP layer maps exceptions to statuses, types, and messages.

### 12.1. Business exception model

```java
// Illustrative example; some imports omitted.
final class OutOfStockException extends RuntimeException {
    OutOfStockException() {
        super("OUT_OF_STOCK"); // Do not use this text as a public message.
    }
}
```

Stable codes must live in an owned catalog, never generated directly from `exception.getMessage()` or `exception.getClass().getSimpleName()`. Class names change during refactors, whereas public error types must not.

### 12.2. `@RestControllerAdvice` returning Problem Details

```java
// Spring MVC; add imports for ResponseEntity, ProblemDetail,
// MessageSource, URI, Locale, HttpHeaders, HttpStatus, MediaType.
@RestControllerAdvice
class ApiProblemAdvice {
    private static final String OUT_OF_STOCK_TYPE =
        "https://api.example.test/problems/order/out-of-stock";
    private static final String OUT_OF_STOCK_CODE =
        "order.out_of_stock";

    private final MessageSource messageSource;

    ApiProblemAdvice(MessageSource messageSource) {
        this.messageSource = messageSource;
    }

    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ProblemDetail> handleOutOfStock(
            OutOfStockException ex,
            Locale locale) {
        String title = messageSource.getMessage(
            "problems.order.outOfStock.title",
            null, locale
        );
        String detail = messageSource.getMessage(
            "problems.order.outOfStock.detail",
            null, locale
        );

        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, detail
        );
        body.setType(URI.create(OUT_OF_STOCK_TYPE));
        body.setTitle(title);
        body.setProperty("code", OUT_OF_STOCK_CODE);

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .header(HttpHeaders.CONTENT_LANGUAGE, locale.toLanguageTag())
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE)
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .body(body);
    }
}
```

Example using application-configured resource bundles with keys:

```properties
# messages_vi.properties — illustrative content, not a file to create
problems.order.outOfStock.title=Không đủ hàng
problems.order.outOfStock.detail=Không thể đặt đủ số lượng sản phẩm đã chọn.
```

```properties
# messages_en.properties — illustrative content
problems.order.outOfStock.title=Out of stock
problems.order.outOfStock.detail=The requested quantity is not currently available.
```

If `MessageSource` is configured with basename `messages`, these resource examples can be loaded per locale. Every app must verify fallback strategy, where the locale comes from, and configuration change effects. Key names inside bundles are **internal** details and can be refactored as long as public `type`/`code` remain unchanged.

**Implementation note:** the `@ExceptionHandler` example maps only one exception type. A complete API must also handle parser failures, Bean Validation, authorization, media types, optimistic locking, and unexpected errors. Never write an `Exception` catch-all returning HTTP 200 or 422 for everything. Spring MVC has its own defaults for Bean Validation errors; if the contract wants 422 instead of the default 400, configure the handler and test explicitly.

### 12.3. Mapping validation errors

When `@Valid @RequestBody` fails, if adopting a `422` policy, the advice layer can extract `FieldError` entries and map them:

```text
Spring FieldError:
  field = items[0].quantity
  code  = Min

Public API validation error:
  pointer = /items/0/quantity
  code    = validation.min
  message = Quantity must be at least 1.
  parameters.min = 1
```

Never emit raw framework constraint names or default messages as public identifiers without normalization. In many cases, default messages include class/field names or change across dependency upgrades. If a body is valid JSON yet binding fails, whether Spring classifies it as `400` or validation classifies it as `422` depends on architecture; document the contract clearly.

## 13. Describing Errors in OpenAPI

OpenAPI 3.0.3 example for `POST /orders`, with a shared Problem Details schema and `code` extension:

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    post:
      summary: Create order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              schema: { type: string }
              description: URI of the new order
        '409':
          description: Resource state or inventory conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
              examples:
                outOfStock:
                  value:
                    type: https://api.example.test/problems/order/out-of-stock
                    title: Out of stock
                    status: 409
                    code: order.out_of_stock
        '422':
          description: Input data failed validation
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '500':
          description: Unexpected internal error
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId: { type: string }
        items:
          type: array
          items:
            type: object
            properties:
              sku: { type: string }
              quantity: { type: integer, minimum: 1 }
    ApiProblem:
      type: object
      description: >
        Custom error profile for Orders API based on RFC 9457.
        type and code are stable identifiers; title/detail are for humans.
      required: [type, title, status, code]
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string, format: uri-reference }
        code: { type: string }
        traceId: { type: string }
        errors:
          type: array
          items:
            type: object
            properties:
              pointer: { type: string }
              code: { type: string }
              message: { type: string }
```

This is an **illustrative contract specific to Orders API**: the `code` field and `required` constraints are chosen by the API, not mandated by RFC 9457 on every Problem Details object. In a real project, document all needed responses (`400`, `401`, `403`, `404`, `415`, `429`, `503` per endpoint), `errors[]` shapes, possible codes, headers like `WWW-Authenticate`/`Retry-After`, and triggering conditions.

An OpenAPI schema only validates **shape**. A response may conform to the schema yet return the wrong `type` for an error, or rename codes between mobile/web releases. Thus contract tests are needed to check both **semantics** and **identifier stability**.

## 14. Version Compatibility and Error Catalog Evolution

Suppose the initial API has:

```json
{
  "type": "https://api.example.test/problems/order/out-of-stock",
  "code": "order.out_of_stock",
  "title": "Out of stock"
}
```

The experience team wants to change `title` to “Product temporarily out of stock”. That is normally a **compatible change**, because clients must not compare titles. However, changing `code` to `inventory.not_enough` or moving `type` to a new URI without a migration plan breaks clients handling the old code. Such changes are **contract changes** and must be managed.

### Evolution principles

1. **Edit prose freely within semantic bounds:** refine `title`/`detail`, add translations, fix typos without changing the error kind.
2. **Keep old `type`/`code` for the same meaning:** never change identifiers just because classes were renamed, directories restructured, or providers swapped.
3. **Add new errors additively:** old clients must fall back via HTTP status.
4. **Never reuse retired codes:** an old code must never take on a new meaning in the future.
5. **When splitting one code into several:** assess impact on old clients, transition windows, docs, and compatibility plans.
6. **Track which clients use which codes:** SDKs, old mobile versions, partners, batch jobs; coordinate deprecation when needed.
7. **Publish status changes if any occur:** HTTP status is part of the contract, not only the JSON body.

If migrating from legacy responses like `{"errorCode": "...", "message": "..."}` to Problem Details, maintain compatibility over a controlled transition window (via version/media type or compatibility layer). Never silently change every response without checking deployed clients.

### What columns should an error catalog have?

| Attribute | Why it is needed |
| --- | --- |
| Type URI, code, and semantic description | Clients know the exact error kind |
| HTTP status, methods/endpoints that can emit it | Publishes HTTP semantics |
| Triggering conditions and example requests | Prevents differing interpretations of the same code |
| Recommended client action | Simplifies UX/SDK implementation |
| Retryability and retry conditions | Prevents unsafe request replays |
| Relevant extensions and privacy constraints | Protects contracts and data |
| Owner, release date, deprecation status | Manages lifecycle |

## 15. Contract Testing: What to Test So Clients Don't Break?

A test asserting only that the response contains the text “Out of stock” is **mis-targeted** if the goal is a machine-readable contract. Key tests:

| Test case | What to verify |
| --- | --- |
| Out of stock | HTTP 409, accurate `type` and `code`, `Content-Type: application/problem+json` |
| Repeat same error with vi-VN / en-US locales | `type`, `code`, and HTTP status **stay identical**; `title`/`detail` may differ |
| Malformed syntax body | HTTP 400, syntax error type; not mistakenly mapped to 422 |
| Syntactically valid body failing validation | HTTP 422 per policy, accurate `errors[i].pointer` and `code` |
| Unauthorized request | Appropriate HTTP 401/403; no data leaked |
| Internal exception | HTTP 5xx, generic error type; no stack trace, SQL, or secrets |
| New/unknown type on client | UI takes safe fallback, does not crash |
| Non-JSON response (proxy/gateway) | Client handles cleanly by HTTP status |
| Cache/language headers | Appropriate language header and caching policy |
| 429/503 errors | `Retry-After` and retry policy honor contract; no excessive retries |

### Spring MVC MockMvc test example

```java
// JUnit + MockMvc sketch; assumes test fixtures created the order and
// a mock service throws OutOfStockException for this request.
@Test
void outOfStockHasStableCodeAcrossLocales() throws Exception {
    for (String language : List.of("vi-VN", "en-US")) {
        mockMvc.perform(post("/orders")
                .header("Accept-Language", language)
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"customerId":"cus-128",
                     "items":[{"sku":"BOOK-01","quantity":5}]}
                    """))
            .andExpect(status().isConflict())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
            .andExpect(jsonPath("$.type").value(
                "https://api.example.test/problems/order/out-of-stock"))
            .andExpect(jsonPath("$.code").value("order.out_of_stock"))
            .andExpect(jsonPath("$.status").value(409));
    }
}
```

This snippet assumes the test environment provides `MockMvc`, `@Test`, fixtures, and a suitable service stub. Add tests verifying title/detail differ across the two locales when `MessageSource` is configured, plus `Content-Language` and language fallback tests. If multiple handlers map errors, verify none accidentally fall into an unintended generic handler.

### Testing from the client perspective

Run a test against a response body containing:

```json
{
  "type": "https://api.example.test/problems/order/out-of-stock",
  "code": "order.out_of_stock",
  "title": "Completely new wording",
  "detail": "Message text may change.",
  "status": 409
}
```

The client must still trigger the stock-update action. If the test fails when `title`/`detail` change, the client depends on prose text. This is a direct test to prevent the anti-pattern.

## 16. Operating and Analyzing Errors Without Exploding Metric Cardinality

Stable error codes help dashboards, yet logging/metrics must be designed carefully:

```json
{
  "timestamp": "2027-01-15T09:15:00Z",
  "level": "INFO",
  "route": "POST /orders",
  "httpStatus": 409,
  "problemType": "https://api.example.test/problems/order/out-of-stock",
  "errorCode": "order.out_of_stock",
  "traceId": "req-82f0"
}
```

- Use normalized `route` templates (e.g., `POST /orders/{id}`), never URIs with random IDs as metric labels.
- Use bounded-value `httpStatus` and `errorCode`; avoid `detail`/`message` as labels because languages and dynamic values create huge cardinality.
- `traceId` is great for log/trace lookup, never for metric labels.
- Redact personal data, tokens, sensitive request contents, and arbitrary parameters when logging.
- Distinguish expected business rejections (like 409 out of stock) from system incidents (5xx); never treat all 4xx as server outages.

A dashboard should reveal which error rose after a release: rising `validation.failed` may mean a client sends a broken schema; rising `order.out_of_stock` may reflect inventory and sales campaigns; rising `service.internal_error` signals an incident needing investigation. Never draw conclusions solely from codes; cross-check against request rates, release events, and traces.

## 17. Common Mistakes

1. **Using `message` in an `if` condition:** client breaks when language or wording changes.
2. **Returning the same `UNKNOWN_ERROR` code for everything:** clients lack enough info to act.
3. **Using HTTP status alone to distinguish all business errors:** errors sharing a status need different handling.
4. **Using a custom `code` while returning HTTP 200 for errors:** breaks protocol semantics.
5. **Exposing exception class names as public codes:** internal refactors become unintended breaking changes.
6. **Translating `code` or `type` per locale:** creates unnecessary multiple identities for the same error.
7. **Returning 500 or 200 for all validation errors:** prevents clients from knowing what data to fix.
8. **Putting SQL/stack traces in `detail`:** leaks sensitive info and expands attack surface.
9. **Changing an old code's meaning:** older clients execute wrong actions after server upgrades.
10. **Lacking a fallback for new codes:** older client versions crash or render blank UIs.
11. **Providing `errors[]` with only prose and no field path/code:** UI cannot highlight the exact input field.
12. **Assuming `ProblemDetail` solves everything automatically:** you still must design mappings, i18n, security, catalogs, and tests.

## 18. Practice Exercise: Designing an Ordering API with Stable Error Contracts

You own `POST /orders`, `PATCH /orders/{id}`, and `GET /orders/{id}`. The system serves a Vietnamese web app, an English mobile app, and a headless partner without a UI.

### Requirements

- Order out of stock: 409, client refreshes product list and suggests editing cart.
- Valid JSON body with `quantity < 1`: 422 per policy, client highlights the field.
- Stale ETag on PATCH: 412, client re-reads the order before editing.
- Missing valid auth: 401, client executes authentication flow.
- API rate limit exceeded: 429, client throttles requests and waits per contract.
- Unexpected DB failure: 5xx, client receives generic notice and lookup ID.

### Task A — Build the error catalog

Create a table with at least six errors. Each row includes `type`, `code`, HTTP status, triggering condition, client action, Vietnamese/English messages, and security policy. Ensure codes do not depend on prose or internal class names.

An illustrative reference solution:

| Scenario | Proposed code | Status | Action |
| --- | --- | --- | --- |
| Out of stock | `order.out_of_stock` | 409 | Refresh stock, edit cart |
| Invalid quantity | `validation.failed` with field code `validation.min` | 422 | Highlight quantity |
| Order version changed | `resource.version_mismatch` | 412 | Re-GET ETag |
| Unauthenticated | `auth.authentication_required` | 401 | Start authentication |
| Quota exceeded | `rate_limit.exceeded` | 429 | Wait / backoff |
| DB unavailable | `service.temporarily_unavailable` or appropriate 5xx type | 503 if temporarily unavailable | Show temporary notice, safe retry |

### Task B — Write two responses for the same error type

Write Vietnamese and English Problem Details responses for the out-of-stock error. Show that `type`, `code`, and status remain identical while `title`/`detail` are allowed to differ. Specify the choice when the client omits `Accept-Language`.

### Task C — Write a client with fallback

Create a handler for `application/problem+json`. It must branch on the specified `type` or `code`, read `errors[]` for forms, handle unknown errors by HTTP status, and not crash when a gateway returns HTML/empty responses.

### Task D — Java/Spring and OpenAPI

Implement `@RestControllerAdvice` mapping a business exception to Problem Details; use `MessageSource` to translate text. Describe `application/problem+json` and at least three error types in OpenAPI. Never use `exception.getMessage()` directly as public `detail` without passing a safety policy.

### Task E — Write tests

Create tests checking HTTP status, `type`, `code`, error schema, locale, per-field error codes, unauthorized access, and 5xx without leaking stack traces. Add a test that completely changes the display wording while verifying the client still handles it correctly via the error code.

### Grading rubric (100 points)

| Category | Points |
| --- | ---: |
| Distinguishing status, type, code, title/detail, and trace ID | 20 |
| Error catalog, URIs, and stable identifiers | 20 |
| Localization and fallback support | 15 |
| Handling validation errors, retries, and conflicts | 15 |
| Java/Spring, OpenAPI, and contract tests | 20 |
| Security and observability | 10 |

## 19. Self-Check Questions

1. Why is comparing `error.message == "Out of stock"` an anti-pattern in a REST API client?
2. How do HTTP status and business error codes differ in granularity?
3. According to Problem Details, should clients use `type`, `title`, or `detail` to distinguish error kinds? Why?
4. Is `code` in a Problem Details body a mandatory RFC 9457 property or an API-designed extension?
5. Can you change “Out of stock” to “Product temporarily out of stock” without changing `type`/`code`?
6. What components should multi-field validation errors return so the client highlights the right field?
7. When a user switches `Accept-Language` from Vietnamese to English, which components should stay unchanged?
8. Why should exception names, SQL, and stack traces not appear in `detail`?
9. When is `409` more appropriate than `422`, and why does `412` have its own distinct meaning?
10. How should a client behave upon receiving a new unknown `type` from a newer server version?
11. When an API returns `429` or `503`, why does retrying also depend on HTTP method, idempotency, and `Retry-After`?
12. Which test helps catch clients that depend on display wording?
13. Why should `traceId` or `detail` never be used as metric labels?
14. If a Java exception is renamed during refactoring, must the public error identifier change?
15. What must be documented in an error catalog so multiple client teams can integrate without reading server source code?

**Key takeaway:** REST APIs need two layers of error information serving two different audiences: **stable codes/types for programs to process** and **changeable, localizable messages for humans**. Use semantically accurate HTTP statuses, designate the Problem Details `type` URI as the primary key, add domain codes if the contract needs them, keep `title`/`detail` safe and understandable, and test so every client keeps working when wording changes.
