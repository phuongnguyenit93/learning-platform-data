# Multi-Cause Errors and Controlling Response Detail Volume

A REST API request can fail for **several reasons at once**. For example, when placing an order, the shipping address is invalid, a product exceeds its allowed quantity, and the promo code cannot be applied. In another case, the request is valid, yet the inventory service is slow, the payment system is unresponsive, and a retry created a conflict. Returning only the first error forces the client to fix and resubmit repeatedly; dumping the entire exception chain risks leaking SQL, tokens, customer data, or infrastructure topology.

The designer's challenge is determining **enough information for the caller to fix the request or decide the next step**, while keeping necessary diagnostic details for operations. This lesson belongs to the **API Errors** chapter of the **INTEGRATION_API_REST** module: applying resource contracts, HTTP methods/codes, Problem Details, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring.

**Goal after this lesson:** distinguish multi-item input validation errors, multi-service failures, and partial-processing outcomes; choose one HTTP status representing the overall request outcome; construct error responses with machine-readable codes; scope returned data by permissions; store diagnostics securely; and verify the contract across both success and failure scenarios.

## 1. “Multiple Causes” Can Mean Three Different Things

| Scenario type | Example | What the client needs to know | What the server should keep for diagnostics |
|---|---|---|---|
| **Multiple errors in one request** | Cart has 3 lines with bad quantities, invalid address, and invalid coupon | List of **disclosable** fields/issues, how to fix, overall HTTP status | Which validators rejected, business rules, safely handled input |
| **One failure with multiple internal causes** | Checkout failed because Inventory timed out and Pricing's circuit breaker is open | Stable error code, retryability, timing/lookup path if any | Dependencies, latency, exception chain, trace, circuit breaker state |
| **Multiple outcomes in a bulk operation** | Import 100 records: 92 succeeded, 8 failed | Per-item outcome/operation, possibly paginated or downloadable report | Per-item processing state, rollback, retries, idempotency, and audit |

These three situations must not share one mechanical response pattern. **Multiple data validation errors** can fit a `400` or `422` response with an `errors` array. **One system outage** should return a safe `5xx` response to the client regardless of how many internal exceptions occurred. **Partial success** requires a contract explicitly stating which items changed and which did not, avoiding calling the entire request “failed” or “succeeded” inaccurately.

### 1.1. Running business example

Suppose the API receives:

```http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Idempotency-Key: 6b340fc2-7207-49ae-a83e-40fc21d6115a
Content-Type: application/json

{
  "items": [
    { "sku": "SKU-A", "quantity": 0 },
    { "sku": "SKU-B", "quantity": 9999 }
  ],
  "shippingAddressId": "addr-42",
  "couponCode": "WINTER"
}
```

In this **hypothetical example**, quantities must fall within 1–100; the address check indicates `addr-42` cannot be used for this order; and coupon `WINTER` is invalid for the cart. An appropriate API can disclose multiple issues at once if they are independent and the caller is permitted to know that information.

Conversely, if `addr-42` belongs to someone else, never reveal “address belongs to tenant B, street...” merely because an error list supports explanations. In that case, the message should say “The selected shipping address cannot be used” or return `404`/`403` per policy and authorization order.

## 2. Two Sides of the Same Error: Public Contract and Internal Diagnostics

Every incident should be viewed at **two layers**:

```mermaid
flowchart LR
    C[Client sends request] --> A[Authentication and authorization]
    A --> V[Validation and business logic]
    V --> D[Dependencies and persistence]
    A --> M[Error classification]
    V --> M
    D --> M
    M -->|Disclosable info| P[HTTP status + Problem Details]
    M -->|Controlled internal events| L[Structured logs + metrics + traces]
    P --> C
    L --> O[Authorized Ops / Security teams]
```

The **public contract** serves the client: whether the outcome is fixable, requires re-authentication, requesting permission, reloading state, or retrying after a delay. **Internal data** serves investigation: exception types, stack traces, dependencies, database errors, routes, deployment versions, and cross-service correlation info.

Never pass raw logger output, stack traces, or `Throwable.getMessage()` directly into `detail`. Exception messages are written for developers and can contain queries, input data, server names, internal endpoints, or secrets.

## 3. Choosing an HTTP Status for the Overall Outcome

A standard HTTP response carries **one status code for the entire request**. If a single request has three field errors, the server cannot put three independent HTTP statuses on the status line. The contract must choose a code reflecting the **overall outcome** and place disclosable issue details in the body.

| Scenario | Suggested HTTP status | Explanation |
|---|---|---|
| Unparseable JSON, wrong data types, or request syntax violation | **400 Bad Request** | Request cannot be understood properly per the input contract. |
| Structurally valid JSON with multiple data constraint errors | **400** or **422 Unprocessable Content** per API convention | Apply consistently; 422 fits when content is understood yet cannot be processed per its instructions. |
| Missing/expired/invalid token | **401 Unauthorized** + `WWW-Authenticate` | Never bypass authentication checks just to list data validation errors. |
| Valid actor denied permission for action | **403 Forbidden** | Never leak another user's resources or data errors. |
| Not found or resource must be hidden | **404 Not Found** | Contract defines when to return 404 to curb resource existence leaks. |
| Current state conflicts, such as resource version or duplicate request with different payload | **409 Conflict**, or **412 Precondition Failed** if `If-Match` fails | Client must refresh state / resolve conflict; do not arbitrarily report validation failure. |
| Quota / rate limit exceeded | **429 Too Many Requests** | May include `Retry-After`. |
| Proxy/gateway received invalid upstream response | **502 Bad Gateway** | Reflects intermediary role of the responding component. |
| Service temporarily unavailable or overloaded | **503 Service Unavailable** | May include `Retry-After` if a retry-delay policy exists. |
| Gateway/proxy timed out waiting on upstream | **504 Gateway Timeout** | Do not slap 504 on every internal service timeout; honor component role. |
| Unexpected internal failure | **500 Internal Server Error** | Return safe message, record detailed cause via internal channels. |

### 3.1. Precedence is not “pick whichever error happens to fail first”

If the same request has both an invalid token and a bad body, a protected resource must verify authentication before disclosing sensitive data-validation results. If the token is valid yet lacks access to an order, never return a list of items existing inside another tenant's order.

A workable guideline:

1. Determine whether the request is permitted to access the endpoint and resource.
2. When needed, check syntax and size limits before deep processing to avoid wasting resources; responses must not leak unauthorized data.
3. Aggregate only validation errors that are **independent and safe to disclose**.
4. If an infrastructure failure makes validation incomplete, never claim all rules were checked.
5. Pick one reasonable HTTP code for the **request status**; detailed errors must obey the same contract and permissions.

In practice, parsers or proxies may reject malformed requests **before** the application authenticates them. Thus the sequence above is a semantic design and leak-prevention principle, not a demand that every HTTP server execute filters in the exact same order. What must be ensured is that protected information never leaks through an error path.

## 4. Standard Response Format: Problem Details per RFC 9457

RFC 9457 defines **Problem Details for HTTP APIs**, typically represented with media type `application/problem+json`. Standard members include:

| Member | Role | Notes |
|---|---|---|
| `type` | Identifies the **problem type**; defaults to `about:blank` if omitted | Should be stable; may point to public explanatory docs. |
| `title` | Short summary for the problem type | Should not change per internal exception. |
| `status` | Numeric HTTP code if included in body | Must match actual status line; body itself does not replace status line. |
| `detail` | Short explanation for this specific occurrence | Avoid sensitive content; not a place to paste stack traces. |
| `instance` | Identifies this occurrence of the problem | May use a support URI/ID; avoid placing tokens or sensitive IDs in URLs. |

APIs may add **extension members** to carry codes, field-level errors, correlation IDs, or retryable hints. RFC 9457 does not mandate a single validation array name; `errors` in the example below is an **API-designed convention** that must be documented clearly.

### 4.1. One response for multiple validation errors

Suppose the server authenticated the actor and confirmed permission to create an order. All input conditions are safe to disclose:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-8c72

{
  "type": "https://api.example.com/problems/order-validation",
  "title": "Order cannot be processed",
  "status": 422,
  "detail": "Some order fields need to be corrected.",
  "code": "ORDER_VALIDATION_FAILED",
  "requestId": "req-8c72",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "QUANTITY_OUT_OF_RANGE",
      "message": "Quantity must be between 1 and 100."
    },
    {
      "pointer": "/items/1/quantity",
      "code": "QUANTITY_OUT_OF_RANGE",
      "message": "Quantity must be between 1 and 100."
    },
    {
      "pointer": "/shippingAddressId",
      "code": "SHIPPING_ADDRESS_UNAVAILABLE",
      "message": "The selected shipping address cannot be used."
    },
    {
      "pointer": "/couponCode",
      "code": "COUPON_NOT_APPLICABLE",
      "message": "This coupon cannot be applied to the order."
    }
  ],
  "truncated": false
}
```

In this body, `code`, `requestId`, `errors`, and `truncated` are **custom-defined extensions**, not mandatory default RFC 9457 fields. `pointer` follows JSON Pointer syntax (RFC 6901): `/items/0/quantity` points directly to the location to fix. If property names contain `~` or `/`, JSON Pointer must escape them as `~0` and `~1` respectively; never concatenate property names from untrusted input directly.

Information that should stay stable in the contract:

- **HTTP status and `type`:** classify the overall problem, helping clients recognize the error class.
- **Machine-readable codes:** e.g., `QUANTITY_OUT_OF_RANGE` works across languages; clients should never parse `message` prose.
- **Field paths:** point to exact fields the client is allowed to know, precise enough to render form errors.
- **Human-readable content:** simple, avoiding echoing sensitive data or exposing internal config.
- **Order/limits:** deterministic response ordering and a published item cap for easy client handling.

This is a sample contract; if an API chooses `400` instead of `422` for validation, apply it consistently from controllers to OpenAPI, SDKs, and tests.

### 4.2. Using `detail` and `errors` in their proper roles

`detail` should summarize the request overall: “Some fields need correction.” `errors[]` explains each disclosable field or rule. Never turn `detail` into a comma-joined concatenation of all errors forcing clients to split it; localization and schema evolution become very difficult.

For errors not tied to a specific field, omit `pointer` or use another classification field such as `target: "order"` defined by contract. Never invent meaningless “fake fields” just so every error has a pointer.

## 5. Controlling Error Count, Depth, and Detail

Returning every detected error sounds helpful, yet can cause harm:

- Requests with thousands of elements produce massive responses and spike CPU/JSON serialization.
- Certain error sets allow probing pricing configs, product catalogs, addresses, tenants, or account existence.
- Input data may hold passwords, tokens, or personal notes; echoing raw values leaks them through logs/browsers.
- Unstable error ordering from async execution makes it hard for frontends to bind errors to fields.
- “Returning every exception” leaks class names, paths, hosts, SQL, keys, and dependency topology.

### 5.1. Concrete bounding rules

A workable policy:

| Property | Example policy | Reason |
|---|---|---|
| Error cap | Return at most **20** field errors per response | Prevents oversized responses and unbounded processing costs. |
| Sorting | By field position or fixed contract order | Predictable output independent of validator timing. |
| Deduplication | Merge errors sharing code and target when no key info is lost | Reduces noise for clients. |
| Payload limits | Cap request size, element count, and JSON depth at the boundary | Prevents giant inputs from forcing millions of validations. |
| Data detail | Return public field names and generic messages; **never raw rejected values** | Limits secret/PII reflection. |
| Truncation state | Set `truncated: true` if list exceeds allowed cap | Client knows more issues remain and can fix and resubmit. |
| Localized message | Stable codes; messages in permitted language | Clients act on codes, independent of prose. |

These numbers are **examples**; an API may pick 10, 50, or a byte limit, provided it is consistent and load-tested. Do not announce “47 more errors remain” if that count discloses sensitive information. The `truncated` flag suffices for most UIs.

### 5.2. When should you report one error instead of aggregating?

Prefer **fail fast** when:

- Unauthenticated or resource permissions are not yet established.
- Request syntax is malformed so structure cannot be validated safely.
- A security error occurred such as invalid token signature, wrong tenant, or out-of-scope data.
- A dependent validator failed and aggregating partial results would falsely suggest full validation ran.
- Aggregation requires querying extensive private data or could act as an enumeration oracle.

Aggregate when conditions are **independent, side-effect-free, cheap to compute, and safe to disclose**. For example, length, format, and quantity checks on the same DTO can be aggregated; checking whether a promo code exists on someone else's account requires caution.

## 6. Preventing Information Disclosure Through Errors: Threat Model

| Risk source | Dangerous response | Recommended response / control |
|---|---|---|
| SQL/database | `duplicate key violates orders_tenant_id_key ...` | `409` with `ORDER_CONFLICT` code or public field error once cause is verified; SQL stays in protected logs. |
| Authentication | “JWT signature verified with secret X”, full token | `401` + appropriate challenge; concise `invalid_token`; never echo tokens or keys. |
| Authorization | “Order 82 belongs to tenant B” | `403` or `404` per policy; never reveal another tenant or owner. |
| Account info | “This email exists but is not activated” in sensitive flows | Low-disclosure message when preventing account enumeration; handle verification via secure channels. |
| Infrastructure | `Connection refused 10.1.2.15:5432`, internal DB host | Appropriate `503` or `500`, stable code and request ID; hosts stay in authorized logs/traces. |
| Personal data | Printing full address, phone, payment card in validation error | Name only the field and rule; mask or drop raw input. |
| Debug information | Stack traces, package names, filenames, classpaths | Public responses contain zero stack traces; investigate via logs/traces. |
| Multi-tenant apps | Looking up resource ID reveals “deleted by tenant B admin” | Do not reveal existence or history outside permissions; stay consistent across GET/search/export. |
| Response timing | Distinct timing between “not found” and “forbidden” enables state probing | Reduce unnecessary signals, test enumeration per risk context; do not promise absolute constant-time across all routes. |

### 6.1. Two overarching security rules

**First, verify authorization before disclosing resource-specific errors.** If user A sends `DELETE /orders/{B-id}`, the API must not reply “B's order is already paid and cannot be deleted” even though the operation is denied. That payment status belongs to B's access scope.

**Second, responses and logs have different data policies, yet both need protection.** Internal logs can record exception types, trace IDs, services, timestamps, and call stacks when genuinely needed; they must still avoid logging access tokens, refresh tokens, passwords, card data, secret request bodies, and unnecessary PII. Internal logging does not mean unlimited retention or unrestricted access.

### 6.2. Never support client-controlled “debug=true”

A dangerous anti-pattern is allowing `?debug=true` or `X-Debug: true` to make public APIs return stack traces, SQL, or request contents. If advanced diagnostics are needed, gate them behind privileged authentication, controlled environments, and auditing; prefer internal lookup by `requestId` over expanding client response verbosity.

## 7. Distinguishing Validation, Business, and Dependency Errors

Helpful rule of thumb when choosing `4xx` vs. `5xx`:

- **Client validation:** request lacks required fields, has wrong types, or values outside contract bounds; `400`/`422` fits API policy.
- **Understandable business conflict:** paid order cannot be cancelled, version changed; use `409` or `412` depending on condition.
- **Authentication and authorization errors:** `401`/`403`, or `404` to conceal resources.
- **Dependency unavailable:** the client may be completely right; never return `422` just because Inventory or Pricing timed out. Pick a `5xx` code matching the API/gateway role and processing state.
- **Unforeseen implementation bug:** `500`, with a minimal public response and thorough internal evidence.

For example, checkout calls Pricing and Inventory. If Pricing rejects a coupon due to published account eligibility rules, that can be a business error. If Pricing times out, **never infer that the coupon is invalid**. Return a temporary failure, apply controlled retries, or transition to async processing.

### 7.1. Do not let internal causes randomize error codes

The same client condition (quantity out of range) must not return 400 sometimes and 409 other times simply because different services ran the validator. Specify in the contract:

| Application error code | Suggested HTTP status | What client should do | Disclosable message |
|---|---|---|---|
| `REQUEST_VALIDATION_FAILED` | 400 | Fix input structure/types/fields | “One or more fields are invalid.” |
| `ORDER_VALIDATION_FAILED` | 422 | Fix values per published rules | “Some fields need adjustment.” |
| `ORDER_STATE_CONFLICT` | 409 | Reload state or pick another action | “Cannot perform this in the current state.” |
| `STALE_VERSION` | 412 | Fetch latest ETag and re-evaluate | “The resource has changed.” |
| `DEPENDENCY_TEMPORARILY_UNAVAILABLE` | 503 | Retry with backoff if safe | “Service temporarily unavailable.” |
| `INTERNAL_ERROR` | 500 | Report error or retry per policy | “Unable to complete the request.” |

Code names are illustrative; what matters is that clients rely solely on **HTTP status, stable codes, and contract fields**, never exception wording.

## 8. Multiple Services Failing Together: Never Expose Exception Chains

A composite request may fan out:

```mermaid
sequenceDiagram
  participant C as Client
  participant API as Checkout API
  participant P as Pricing Service
  participant I as Inventory Service
  participant L as Logs / Traces
  C->>API: POST /checkout
  par Parallel calls
    API->>P: Fetch price
    P--xAPI: Timeout
  and
    API->>I: Reserve stock
    I--xAPI: Transient 503
  end
  API->>L: Record trace + internal causes
  API-->>C: 503 + safe Problem Details
```

Clients normally **do not need to know** Pricing's IP, Inventory's queue name, or each dependency's stack trace. An appropriate response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5
X-Request-ID: req-23ad

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The operation cannot be completed right now.",
  "code": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
  "requestId": "req-23ad"
}
```

`Retry-After: 5` is only an example **when the server has a 5-second retry policy**; never fabricate arbitrary recovery times without basis. For `POST` operations, clients retry only if the contract supports idempotency and write status is reconciled; a timeout after business state committed may not be safe to replay blindly.

### 8.1. Handling partial side effects on the backend

If stock reservation succeeded and Pricing then failed, the system must know how to **release stock, compensate, persist an operation to resume**, or follow a reconcilable workflow. An HTTP status alone never creates cross-service transactions.

Avoid the pattern: returning 500 while the server already persisted the order or charged money, leaving the client blind. For multi-step operations, consider an operation resource:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-717
Content-Type: application/json

{
  "operationId": "op-717",
  "status": "PENDING",
  "statusUrl": "/api/v1/operations/op-717"
}
```

The client polls `GET /api/v1/operations/op-717`; final statuses can be `SUCCEEDED`, `FAILED`, or other contract-defined business states. `202` **only means accepted for processing**, not that all steps are guaranteed to succeed. Operation IDs and access must be scoped to actor/tenant, with retention and unauthorized-access protection.

## 9. Batch Operations: Multiple Outcomes Do Not Mean One Validation Error List

Suppose an API imports 100 customers. Two designs have **different atomicity guarantees**:

**All-or-nothing:** validate the entire list upfront; commit only if all items are valid. If 8 items fail, return `422` or `400` per contract with an indexed error array; **zero items are created**. Fits when business integrity requires the entire set.

**Partial success:** process each item independently; 92 succeed, 8 fail. You can return `200 OK` with a published summary and per-item results structure, or use an asynchronous operation returning `202` for long-running imports. Never force the overall HTTP code to say “everything failed”.

Example response for **synchronous bulk import with partial success**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "processed": 3,
  "succeeded": 2,
  "failed": 1,
  "results": [
    { "clientItemId": "line-01", "status": "CREATED", "resourceId": "customer-91" },
    {
      "clientItemId": "line-02",
      "status": "REJECTED",
      "code": "INVALID_CONTACT",
      "message": "Contact information is invalid."
    },
    { "clientItemId": "line-03", "status": "CREATED", "resourceId": "customer-92" }
  ]
}
```

Here HTTP `200` means **the batch request was processed under a partial-success contract**, with per-item results inside the body. Do not use `207 Multi-Status` merely because of “multiple errors”: `207` originates from WebDAV (RFC 4918) with its own semantics and representation; general REST APIs should choose it only for specific contract/interoperability reasons.

To keep batches safe, ensure:

- Stable per-item identifiers, deduplication, and accurate results on client retries.
- Limits on item count per request; paginate or offer a downloadable report for very large results.
- One failing item never leaks another tenant's data.
- Clear transaction boundaries: per-item independence vs. whole-batch atomicity.
- Guidance so clients do not resubmit already-succeeded items if operations lack idempotency.

## 10. Designing a Unified Error Contract

The contract should specify:

| Field | Required by example contract? | Notes |
|---|---|---|
| `type`, `title`, `status` | Yes | Problem Details members; body `status` must match actual HTTP status. |
| `detail` | Optional | Concise, safe to disclose, never parsed by clients. |
| `code` | Yes | Stable application code, never reflecting internal exception names. |
| `requestId` | Yes when generated/read by system | Correlation ID aiding investigation; never use tokens or request bodies as IDs. |
| `errors[]` | When multiple disclosable issues exist | Uses dedicated schema; items include `code` and `field`/`pointer` where applicable. |
| `truncated` | When capping error counts | Signals unreturned issues remain without necessarily disclosing exact totals. |
| `Retry-After` | When grounded retry guidance exists | An HTTP response header, not mandatory for every 503 error. |

**Do not force an `errors[]` array onto every scenario.** For auth failures or 500s, `type`, `title`, `status`, `code`, and `requestId` usually suffice. Clients should treat an absent array as valid per schema.

### 10.1. Rules for naming error codes

Application codes should:

1. Endure across language and framework changes; e.g. `ORDER_VALIDATION_FAILED` instead of class name `MethodArgumentNotValidException`.
2. Distinguish outcomes cleanly enough for clients to act; avoid overly granular codes revealing SQL tables or internal structure.
3. Have an owner and an add/edit/deprecate process; never repurpose a code for another meaning.
4. Be documented alongside HTTP statuses and usage scenarios in OpenAPI.
5. Never use codes exposing details of unauthorized resources, such as `TENANT_B_ORDER_EXPIRED`.

For field error codes, prefer stable tokens like `REQUIRED`, `OUT_OF_RANGE`, `INVALID_FORMAT` when safe to disclose. `message` is user-facing display text, translatable without altering client logic.

## 11. Java/Spring Boot: Safe Multi-Error Validation Handling

Examples use **Spring Boot 3 / Spring MVC / Jakarta Bean Validation**. Code snippets illustrate mechanisms: applications need matching Web, Validation, and Security dependencies, plus real DTO schemas and business rules.

### 11.1. DTO with input constraints

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import java.util.List;

public record CreateOrderRequest(
    @NotEmpty @Size(max = 100) List<@Valid OrderLine> items,
    @NotBlank String shippingAddressId,
    String couponCode
) {
    public record OrderLine(
        @NotBlank String sku,
        @NotNull @Min(1) @Max(100) Integer quantity
    ) {}
}
```

A controller can use:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {
    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping("/api/v1/orders")
    @ResponseStatus(HttpStatus.CREATED)
    public OrderResponse create(@Valid @RequestBody CreateOrderRequest request) {
        return service.create(request);
    }
}
```

`OrderApplicationService` and `OrderResponse` are illustrative application types. In production, the service must enforce order creation permissions, tenant checks, business rules, atomicity, and idempotency. Bean Validation only proves constraints declared on the DTO, not those controls.

### 11.2. Using ProblemDetail and capping errors

Spring MVC typically throws `MethodArgumentNotValidException` when `@Valid` constraints on a request body fail. A handler can return a bounded error array and **never echo rejected values**:

```java
import java.net.URI;
import java.util.Comparator;
import java.util.List;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;
import org.springframework.web.context.request.WebRequest;

@ControllerAdvice
public class ApiValidationExceptionHandler extends ResponseEntityExceptionHandler {
    private static final int MAX_PUBLIC_ERRORS = 20;

    public record PublicFieldError(String field, String code, String message) {}

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        List<PublicFieldError> issues = ex.getBindingResult()
            .getFieldErrors().stream()
            .map(error -> new PublicFieldError(
                error.getField(),
                "INVALID_FIELD",
                "The field value is invalid."))
            .distinct()
            .sorted(Comparator.comparing(PublicFieldError::field))
            .limit(MAX_PUBLIC_ERRORS)
            .toList();

        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setType(URI.create(
            "https://api.example.com/problems/request-validation"));
        problem.setTitle("Request validation failed");
        problem.setDetail("One or more request fields are invalid.");
        problem.setProperty("code", "REQUEST_VALIDATION_FAILED");
        problem.setProperty("errors", issues);
        problem.setProperty(
            "truncated",
            ex.getBindingResult().getFieldErrorCount() > MAX_PUBLIC_ERRORS);

        // ResponseEntityExceptionHandler returns the problem body per status,
        // without sending exceptions or rejected values to the client.
        return handleExceptionInternal(
            ex, problem, headers, HttpStatus.BAD_REQUEST, request);
    }
}
```

Explaining the limitations:

- The example uses `field` with Spring's field path syntax (like `items[0].quantity`), **not** assuming it is a JSON Pointer. If using `pointer`, implement a converter and verify proper JSON Pointer escaping.
- `INVALID_FIELD` and the message are kept very general to avoid accidentally echoing inputs. On approved public DTOs, constraints like `@Min` and `@NotBlank` can be mapped to more specific codes. Never return `error.getRejectedValue()` or raw exception messages directly.
- The sample uses `400` for Bean Validation with a 20-item limit; if choosing `422`, specify the split clearly and update handler, tests, and OpenAPI together.
- `truncated` above relies on the original field error count; if you want to report **exact** truncation after deduplication, normalize/deduplicate before counting. That is a contract choice, not an automatic behavior.
- The code does not yet cover cross-field validation, business errors, or exceptions outside MVC. Those need dedicated mappings so HTTP semantics are never overwritten.

### 11.3. Mapping business and system errors

Never write `catch (Exception e) { return 400; }` in controllers. Define stably named business exceptions separate from dependency failures:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderBusinessErrorHandler {

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> handleConflict(OrderStateConflictException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setType(URI.create(
            "https://api.example.com/problems/order-state-conflict"));
        problem.setTitle("Order state conflict");
        problem.setDetail("The order cannot be changed in its current state.");
        problem.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
```

`OrderStateConflictException` is an **application-defined exception type**. The handler uses only **approved** codes and messages, never copying `ex.getMessage()`. For unexpected server errors, global error handling must emit a minimal `500` response and log the exception on a protected internal channel. Never let debug error pages, SQL, or stack traces escape to production.

**Spring Security note:** authentication and authorization errors can occur in the **security filter chain before reaching controllers**, so `@RestControllerAdvice` does not replace `AuthenticationEntryPoint` and `AccessDeniedHandler`. With Bearer tokens, ensure `401` carries `WWW-Authenticate`; `403` may carry `insufficient_scope` when appropriate, without revealing unauthorized permissions or resources.

### 11.4. JSON parse failures vs. multi-field validation errors

For instance, `"items": "abc"` when a DTO expects a list usually triggers a message-reading failure (`HttpMessageNotReadableException`), not `MethodArgumentNotValidException`. Return a parse error code like `MALFORMED_REQUEST` with `400`, rather than attempting to guess a full list of field errors when the parser could not construct a valid object. Check handlers and framework defaults so raw JSON fragments holding secrets are never echoed.

## 12. Traces, Logs, and Correlation IDs: Investigate Without Leaking

When multiple dependencies fail together, **record all normalized causes internally** rather than concatenating them into the public response.

| Channel | Should record | Must avoid |
|---|---|---|
| HTTP response | HTTP status, problem `type`, error code, request ID, safe field errors | SQL, internal hosts, stack traces, secrets, other users' emails/addresses |
| Structured logs | Request/correlation ID, route template, service, error category, dependency, elapsed time, outcome | Raw Authorization, cookies, refresh tokens, full request bodies containing PII |
| Traces | Per-dependency spans, latency, error codes, retry/circuit breaker, step links | Embedding payment data, tokens, or sensitive payloads in attributes |
| Metrics | 4xx/5xx rates by route, error category, latency, saturation, retries | High-cardinality/leaky labels like request ID, user ID, secrets |
| Audit | Authorized actor/tenant, action, target object, permission decision, sensitive mutations | Logging all resource payloads or granting overly broad audit read access |

Example **hypothetical sanitized log**:

```json
{
  "time": "2026-11-18T09:00:00Z",
  "level": "ERROR",
  "service": "checkout-api",
  "requestId": "req-23ad",
  "traceId": "e6ffb0d9f9454b86b919ee24a753d9d0",
  "route": "POST /api/v1/checkout",
  "httpStatus": 503,
  "errorCode": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
  "dependencies": [
    {"name": "pricing", "outcome": "TIMEOUT"},
    {"name": "inventory", "outcome": "UNAVAILABLE"}
  ],
  "elapsedMs": 1600
}
```

Internal logs must also be protected by access controls, retention limits, encryption, and redaction. Not every “internal” piece of data may be logged: some personal data must be minimized or excluded altogether.

### 12.1. Generating and using request IDs

The system should generate IDs at a trusted boundary or validate/normalize IDs from permitted upstreams. Clients may send `X-Request-ID`, yet **unbounded lengths or control characters must never be trusted blindly**. Once a valid ID is established, return it to the client, propagate it downstream, attach it to traces/logs, and use it for support lookup.

A correlation ID **is not an authentication secret** and grants no right to read logs. Never expose a public endpoint like `GET /debug/{requestId}` returning raw stack traces merely because the caller knows the request ID.

## 13. OpenAPI: Describing Multi-Error Contracts in Detail

A condensed OpenAPI 3.1 spec for the order creation endpoint:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/v1/orders:
    post:
      summary: Create an order
      security:
        - bearerAuth: []
      responses:
        "201":
          description: Order created
        "400":
          description: Request cannot be parsed or has invalid fields
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "401":
          description: Authentication required or invalid
          headers:
            WWW-Authenticate:
              description: Authentication challenge
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "403":
          description: Not permitted to create an order
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "409":
          description: Conflict with current order or idempotency state
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "422":
          description: Valid request structure with business validation errors
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "429":
          description: Too many requests
          headers:
            Retry-After:
              schema:
                type: string
        "503":
          description: Dependency temporarily unavailable
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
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
        detail:
          type: string
        code:
          type: string
          description: Stable application error code
        requestId:
          type: string
          description: Server-controlled correlation identifier
        truncated:
          type: boolean
        errors:
          type: array
          maxItems: 20
          items:
            $ref: "#/components/schemas/PublicValidationIssue"
    PublicValidationIssue:
      type: object
      required: [code, message]
      properties:
        pointer:
          type: string
          description: JSON Pointer to a public request field, when available
        field:
          type: string
          description: Public DTO field path such as items[0].quantity, when used
        code:
          type: string
        message:
          type: string
```

**Point to unify in practice:** the example schema accepts both `field` (used by the Bean Validation handler in section 11) and `pointer` (used in the 422 business error in section 4). Any specific error only needs one contracted path style, and unifying on a single style is preferred when possible. Document the difference between `400` for Bean Validation and `422` for business validation; never implement one behavior while OpenAPI documents another.

The spec can be refined using `oneOf` per error type and concrete response examples. Even a shared schema should distinguish errors carrying `errors[]` from server failures carrying only a generic code. Client generators must preserve HTTP statuses and headers rather than collapsing all errors into a single string.

## 14. Testing: Right Code, Right Details, Right Business Outcome

### 14.1. Core test matrix

| Test ID | Input / scenario | What must be verified |
|---|---|---|
| VAL-01 | Two DTO fields invalid simultaneously | Returns 400 with two public field errors, zero raw rejected values. |
| VAL-02 | Unparseable JSON | Returns 400 with parse code; never leaks body, parser stack trace, or class names. |
| VAL-03 | 25 independent field errors | Returns at most 20 items, accurate `truncated` flag, stable order. |
| VAL-04 | One field violates two constraints | Merged/preserved per published policy; no noisy duplication. |
| VAL-05 | Multiple disclosable business errors | Returns 422 with schema-compliant codes and pointers; no order written. |
| AUTH-01 | Missing/invalid/expired token | 401 + `WWW-Authenticate`; does not expose protected validation errors. |
| AUTH-02 | Valid token lacking permission to create order | 403; never hints at checking another tenant's data. |
| TEN-01 | Accessing another tenant's resource | 403/404 per policy; leaks no tenant name, content, or state. |
| CON-01 | Conflicting resource state | 409/412 under right conditions; client gets stable code to resolve. |
| DEP-01 | Pricing times out on valid request | Appropriate 503/5xx, response lacks internal URLs, logs carry trace. |
| DEP-02 | Two dependencies fail together | Does not return exception chain; internal logs capture evidence of each. |
| SYS-01 | Unforeseen runtime exception | 500, generic body, zero stack trace/SQL/tokens. |
| BATCH-01 | All-or-nothing batch with one bad item | Zero items committed; valid per-item errors. |
| BATCH-02 | Partial success | Success/failure counts match persisted state; client knows which items succeeded. |
| RET-01 | Client retries POST after timeout | No duplicate order when using idempotency key and proper result store. |
| DOC-01 | Responses across 400/401/403/409/422/503 | Match OpenAPI schema, HTTP status/headers, Content-Type. |
| LEAK-01 | Input contains tokens, SQL fragments, email, control chars | Responses and logs redact safely; sensitive data not echoed. |

Verify **database, outbox, audit, and side effects** after failure tests. An API might return 422 yet already have persisted an order before the final validator ran, violating the “no order created” contract.

### 14.2. MockMvc example for multi-field errors

This example assumes the controller and `ApiValidationExceptionHandler` from section 11 exist:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderErrorContractTest {
    @Autowired MockMvc mvc;

    @Test
    void invalidOrderReturnsLimitedSafeFieldErrors() throws Exception {
        String json = """
            {
              "items": [{"sku":"SKU-A","quantity":0}],
              "shippingAddressId":""
            }
            """;

        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:create")))
                .content(json))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.code")
                .value("REQUEST_VALIDATION_FAILED"))
            .andExpect(jsonPath("$.errors.length()").value(2))
            .andExpect(jsonPath("$.errors[0].field").exists())
            .andExpect(jsonPath("$.trace").doesNotExist());
    }
}
```

**Note on test preconditions:** the example uses `spring-security-test` to construct a mock JWT with authority `SCOPE_orders:create`. The project must configure matching security matchers/authorities, otherwise filters may return 401/403 before Bean Validation executes. Also assert the response lacks rejected values; never relax security just to let validation tests run. MockMvc exercises serializers/controllers, yet a mocked JWT **does not prove** real signature or issuer/audience verification works; write separate integration tests and check database state.

## 15. Practice Exercise: Multi-Condition Warehouse Receipt API

### Prompt

REST API `POST /api/v1/receipts` receives a warehouse receipt with 50 line items. Business rules require:

- Each line has `sku`, `quantity` (1–500), and `warehouseId`; certain SKUs are disallowed in cold-storage warehouses.
- The caller belongs to a tenant and holds `receipts:create`; must never receive any information about another tenant's warehouses.
- If **any line is invalid**, the entire receipt **must not be created**.
- During peak hours, Warehouse Service may time out; clients can retry with `Idempotency-Key`.
- The contract publishes at most 10 field errors per request; server errors leak no exceptions, SQL, or hostnames.
- Every error response carries a stable code and request ID; the system enforces role-scoped logging/tracing.

Design:

1. An HTTP status matrix for: missing token, missing permission, malformed JSON, 12 quantity errors, SKU incompatible with warehouse, cross-tenant warehouse, Warehouse timeout, duplicate idempotency key with a different payload.
2. A Problem Details response when four public errors occur, including `errors[]` and `truncated` per contract.
3. Evaluation order across authentication, tenant membership, DTO validation, warehouse checks, and the persistence transaction.
4. Procedure for aggregating up to 10 items, handling duplicate errors, preserving stable order, and avoiding sensitive input reflection.
5. Safe retry flow when the request committed before the client lost connection; how to return the prior result by idempotency key.
6. OpenAPI spec and at least 8 tests covering security, validation, transactions, timeouts, and log sanitization.

### Reasoning hints

| Scenario | Reasonable decision |
|---|---|
| Missing token | 401 and authentication challenge; reveal no warehouse details. |
| Token present without `receipts:create` | 403; never check warehouses before denying permission. |
| Malformed JSON syntax | 400 with generic error; never guess all fields before parsing succeeds. |
| 12 invalid quantity values | 400/422 per chosen convention, max 10 errors, `truncated: true`. |
| SKU disallowed in cold warehouse | 422 if part of published business rules and warehouse is authorized. |
| Warehouse belongs to another tenant | 403/404 per policy, never name the owner; enforce authorization before validation. |
| Warehouse Service timeout | Appropriate 503/5xx; never blame “warehouseId invalid” when unverified. |
| Same idempotency key, different payload | 409 or contract conflict code; never create a new receipt. |

A sound design ensures **zero database commits occur for the entire receipt** whenever any required validation fails. Responses must reflect true business state—including across timeouts and retries—rather than merely producing JSON with the right field names.

## 16. Common Anti-Patterns

1. **Concatenating every exception message into responses:** leaks SQL, tokens, stack traces, and internal structure.
2. **Catching every exception and returning 400:** hides infrastructure errors, causes futile client edits, and skews monitoring.
3. **Returning unlimited error arrays:** open to resource exhaustion or data-probing abuse.
4. **Returning only the first error in every case:** poor form UX, forcing multiple round-trips when independent errors can be aggregated safely.
5. **Putting all rejected values into `errors[]`:** accidentally echoes passwords/PII and dangerous characters.
6. **Running data validation before resource access checks:** leaks another tenant's state via error messages.
7. **Exposing Java exception names as public codes:** framework refactors break clients and leak implementation details.
8. **Using 422 when a dependency times out:** blames the client despite a valid request.
9. **Returning 200 with an errors array while omitting per-item status:** clients cannot tell how much data persisted in a batch.
10. **Returning 202 and treating it as final success:** obscures job tracking, retries, and reconciliation duties.
11. **Replaying POST after timeout without idempotency:** creates duplicate orders or double charges.
12. **Logging raw Authorization headers or request bodies for debugging:** leaks sensitive data through observability pipelines.
13. **Trusting arbitrary client-sent request IDs:** risks log injection, oversized payloads, and correlation tampering.
14. **OpenAPI drifting from actual responses:** SDKs miss fields, misread 400/422, or ignore Retry-After.

## 17. Pre-Release Checklist

- [ ] HTTP codes accurately express the request outcome: 400/422 for validation, 401/403 for auth/permissions, 409/412 for conflicts, appropriate 5xx for infrastructure failures.
- [ ] Responses use `application/problem+json` with documented `type`, `title`, `status`, and extensions; HTTP status and body align.
- [ ] Field-error arrays have stable `code` and contract-compliant `field`/`pointer`, never exposing rejected values.
- [ ] Error counts and request size/depth are bounded, stably ordered, and signal truncation when needed.
- [ ] Authentication and authorization protect tenant/resource data before disclosing related validation results.
- [ ] Public responses contain no tokens, SQL, stack traces, class names, internal IPs/hosts, or unauthorized customer data.
- [ ] Dependency failures return safe responses with thorough internal traces/logs; never misreported as validation.
- [ ] Multi-step writes enforce transactions/workflows, idempotency/retries, and real state reconciliation.
- [ ] Batch APIs state all-or-nothing vs. partial success, per-item outcomes, and retry rules clearly.
- [ ] Request/trace IDs are safely generated or normalized, propagated across services, and never grant log access.
- [ ] OpenAPI and SDKs document errors, headers, schemas, and pagination/operation rules for large results.
- [ ] Positive/negative tests verify HTTP statuses, bodies, committed data, zero data leakage, and operational events.

## 18. Reference Standards

- **RFC 9110 — HTTP Semantics:** meanings of 4xx/5xx status codes, request preconditions, and related headers. https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` structure and extension members. https://www.rfc-editor.org/rfc/rfc9457.html
- **RFC 6901 — JavaScript Object Notation (JSON) Pointer:** JSON Pointer paths to failing fields. https://www.rfc-editor.org/rfc/rfc6901.html
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer challenges, `invalid_token`, and `insufficient_scope`. https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 4918 — HTTP Extensions for Web Distributed Authoring and Versioning (WebDAV):** origin of 207 Multi-Status. https://www.rfc-editor.org/rfc/rfc4918.html
- **OpenAPI Specification 3.1:** describing responses, error schemas, and security. https://spec.openapis.org/oas/v3.1.0

**Key takeaway:** one request can carry **multiple user-fixable errors**, one failure can have **multiple internal causes**, or one batch can produce **multiple per-item successes/failures**. The HTTP status reflects the overall outcome; Problem Details and extensions deliver **only the information the client is authorized and needs to know**; logs and traces guard private diagnostics. Reviewing error design requires checking both public data safety and business side-effect correctness.
